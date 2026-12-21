import unittest
from logistics_core.errors import Action, ErrorFacts, ErrorKind as K, Safety, classify


class ErrorTests(unittest.TestCase):
    def test_http_transient(self):
        for status in (408, 429, 500, 502, 503, 504):
            with self.subTest(status=status):
                self.assertIs(classify(ErrorFacts(K.HTTP, status), Safety.READ).action, Action.RETRY)

    def test_http_permanent(self):
        for status in (400, 401, 403, 404, 501, 418, 200, None):
            with self.subTest(status=status):
                self.assertIs(classify(ErrorFacts(K.HTTP, status), Safety.READ).action, Action.STOP)

    def test_confirmed_expiry_only(self):
        self.assertIs(classify(ErrorFacts(K.HTTP, 401, True), Safety.READ).action, Action.REFRESH_AUTH)
        self.assertIs(classify(ErrorFacts(K.HTTP, 401, True), Safety.AUTH).action, Action.STOP)
        self.assertIs(classify(ErrorFacts(K.HTTP, 403, True), Safety.READ).action, Action.STOP)

    def test_conflicting_facts(self):
        self.assertIs(classify(ErrorFacts(K.TIMEOUT, 403), Safety.READ).action, Action.STOP)
        self.assertIs(classify(ErrorFacts(K.HTTP, 503), Safety.LOCAL_REPLAY_SAFE).action, Action.STOP)

    def test_local_safety_required(self):
        for kind in (K.DB_BUSY, K.FILE_TRANSIENT):
            self.assertIs(classify(ErrorFacts(kind), Safety.LOCAL_REPLAY_SAFE).action, Action.STOP)
            self.assertIs(classify(ErrorFacts(kind, replay_safe=True), Safety.LOCAL_REPLAY_SAFE).action, Action.RETRY)

    def test_commit_unknown(self):
        self.assertIs(classify(ErrorFacts(K.COMMIT_UNKNOWN, replay_safe=True), Safety.LOCAL_REPLAY_SAFE).action, Action.RECONCILE_COMMIT)

    def test_mutation_default_unknown(self):
        for facts in (ErrorFacts(K.TIMEOUT), ErrorFacts(K.HTTP, 503), ErrorFacts(K.HTTP, 400), ErrorFacts(K.PARSE_ERROR)):
            self.assertIs(classify(facts, Safety.EXTERNAL_MUTATION).action, Action.VERIFY_ONLY)
        self.assertIs(classify(ErrorFacts(K.HTTP, 403, definitive_rejection=True), Safety.EXTERNAL_MUTATION).action, Action.STOP)

    def test_business_errors(self):
        for kind in (K.IDENTITY_CONFLICT, K.MAPPING_ERROR, K.RATE_NOT_FOUND, K.SCHEMA_ERROR, K.STORAGE_ERROR, K.INTEGRITY_ERROR, K.UNKNOWN):
            self.assertIs(classify(ErrorFacts(kind), Safety.READ).action, Action.STOP)
