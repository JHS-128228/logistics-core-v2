"""Synthetic-only logging probe for the prepared Windows paths."""
import argparse
from datetime import datetime, timezone
import errno
import json
import os
from pathlib import Path
import secrets
import sys
import time
from unittest.mock import patch

from logistics_core.event_log import EventLog, LogError, Stage, Outcome, work_view
from logistics_core.paths import PathLayout, PathError
from logistics_core.raw_store import save_response, ContentDisposition, ResponsePurpose, RawStoreError
from logistics_core.retry import Budget, Dependencies


def probe(layout):
    account='NV'+str(10**17+secrets.randbelow(9*10**17))
    day='20000101'
    execution=account+'-'+day+'-Q01-E01'
    attempt=execution+'-REQ001-A01'
    logbase=layout.require_directory(layout.logs_dir)
    daydir=logbase/day
    created_day=False
    try:
        daydir.mkdir(); created_day=True
    except FileExistsError:
        pass
    layout.require_directory(daydir)
    logns=daydir/account
    rawbase=layout.require_directory(layout.root/'data/naver/raw/logistics_core')
    rawns=rawbase/account
    logns.mkdir()
    raw_created=False; writer=None; rawfile=None
    report={}
    try:
        rawns.mkdir(); raw_created=True
        writer=EventLog(layout,'naver',execution)
        row=writer.execution(Stage.WORK,Outcome.STARTED)
        if work_view(row)['message']!='업무 시작': raise LogError('PROBE_WORK_VIEW_FAILED')
        report['work_view']=True
        result=save_response(layout,'naver',attempt,datetime.now(timezone.utc),b'{"synthetic_probe":true}',ContentDisposition.ORIGINAL,Budget(time.monotonic()+30,0,3),Dependencies(record=writer.record_attempt),purpose=ResponsePurpose.ORDER_RESPONSE)
        if result.stored is not None: rawfile=layout.root/result.stored.relative_path
        if not result.success or rawfile is None: raise LogError('PROBE_RAW_SAVE_FAILED')
        row=writer.storage(result,attempt)
        if row['raw_ref']!=result.stored.relative_path or row['sha256']!=result.stored.sha256: raise LogError('PROBE_RAW_REF_FAILED')
        report['raw_reference']=True
        old=writer.path.read_bytes()
        try: EventLog(layout,'naver',execution)
        except LogError as exc:
            if exc.code!='LOG_EXISTS': raise
        else: raise LogError('PROBE_COLLISION_FAILED')
        if writer.path.read_bytes()!=old: raise LogError('PROBE_COLLISION_FAILED')
        report['collision_blocked']=True
        real_open=os.open; calls=0
        def once(*a,**k):
            nonlocal calls
            calls+=1
            if calls==1: raise OSError(errno.EBUSY,'synthetic open failure')
            return real_open(*a,**k)
        with patch('logistics_core.event_log.os.open',side_effect=once):
            writer.execution(Stage.WORK,Outcome.SUCCEEDED,budget=Budget(time.monotonic()+30,0,3),dependencies=Dependencies(wait=lambda _:False))
        rows=[json.loads(line) for line in writer.path.read_text(encoding='utf-8').splitlines()]
        if calls!=2 or [r['event_seq'] for r in rows]!=[1,2,3,4] or rows[-1]['outcome']!='SUCCEEDED': raise LogError('PROBE_SEQUENCE_FAILED')
        report.update(retry_verified=True,sequence_verified=True,path_utf16_units=len(str(writer.path).encode('utf-16-le'))//2)
        with patch('logistics_core.event_log.os.fsync',side_effect=OSError(errno.EBUSY,'synthetic uncertain fsync')) as m:
            try: writer.diagnostic(Stage.WORK,budget=Budget(time.monotonic()+30,0,3))
            except LogError as exc:
                if exc.code!='LOG_APPEND_UNCERTAIN': raise
            else: raise LogError('PROBE_UNCERTAIN_FAILED')
            if m.call_count!=1: raise LogError('PROBE_REPLAY_FAILED')
        old=writer.path.read_bytes()
        try: writer.diagnostic(Stage.WORK)
        except LogError as exc:
            if exc.code!='LOG_WRITER_BLOCKED': raise
        else: raise LogError('PROBE_UNCERTAIN_FAILED')
        if writer.path.read_bytes()!=old: raise LogError('PROBE_REPLAY_FAILED')
        report['uncertain_append_blocked']=True
    finally:
        if writer is not None:
            layout.require_file(writer.path); writer.path.unlink()
        if rawfile is not None:
            layout.require_file(rawfile)
            if not rawfile.is_relative_to(rawns): raise LogError('PROBE_CLEANUP_SCOPE')
            rawfile.unlink()
        if raw_created:
            for directory in (rawns/day/'Q01'/'E01',rawns/day/'Q01',rawns/day,rawns):
                if directory.exists(): layout.require_directory(directory); directory.rmdir()
        layout.require_directory(logns); logns.rmdir()
        if created_day:
            # Another legitimate execution may now use this date. Never remove it recursively.
            try: daydir.rmdir()
            except OSError:
                if not any(daydir.iterdir()): raise
        report['cleanup']=True
    return report


def main():
    p=argparse.ArgumentParser(description=__doc__); p.add_argument('--root',required=True,type=Path); args=p.parse_args()
    report=dict(status='BLOCKED',python=sys.version.split()[0],api_calls=0,db_content_reads=0,db_writes=0,failure_injection='synthetic open EBUSY and fsync EBUSY')
    try:
        if os.name!='nt' or not args.root.drive or args.root.drive.startswith('\\\\'): raise LogError('WINDOWS_LOCAL_DRIVE_REQUIRED')
        report['verified']=probe(PathLayout.connect_live(args.root)); report['status']='LOG_STORAGE_VERIFIED'
    except (LogError,PathError,RawStoreError) as exc: report['error']=exc.code
    except (OSError,AssertionError): report['error']='PROBE_IO_OR_CHECK_FAILED'
    print(json.dumps(report,indent=2)); return 0 if report['status']=='LOG_STORAGE_VERIFIED' else 1

if __name__=='__main__': raise SystemExit(main())
