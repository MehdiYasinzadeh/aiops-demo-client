"""Run with: python3 -m unittest discover -s scripts"""
import unittest

from extract_errors import extract, signature

LOG = """\
2026-01-01 10:00:00 INFO  [OrderService:10] - order received
2026-01-01 10:00:01.250 DEBUG [OrderService:11] : loading
[2026-01-01 10:00:02] ERROR [worker-1]: Tx.java (x.y:5) transaction failed
org.springframework.orm.jpa.JpaSystemException: boom
\tat org.springframework.orm.Foo.bar(Foo.java:1)
\tat com.acme.Repo.find(Repo.java:7)
\tat com.acme.A.a(A.java:1)
\tat com.acme.B.b(B.java:1)
Caused by: java.sql.SQLException: no connection
\t... 3 more
2026-01-01 10:00:03 ERROR [PolicyService:2030] -
java.lang.IllegalStateException: bad state
\tat com.acme.Policy.run(Policy.java:3)
"""


class ExtractTest(unittest.TestCase):
    def setUp(self):
        self.records = list(extract(LOG.splitlines(True), "sample", context=2))

    def test_only_errors_with_full_trace(self):
        self.assertEqual(2, len(self.records))
        first = self.records[0]
        self.assertEqual(("sample-1", "worker-1", 3), (first["id"], first["thread"], first["line"]))
        self.assertEqual(7, len(first["stack_trace"]))

    def test_context_is_previous_events_with_short_traces(self):
        self.assertEqual(["INFO", "DEBUG"], [e["level"] for e in self.records[0]["context_before"]])
        previous_error = self.records[1]["context_before"][-1]
        self.assertEqual(4, len(previous_error["stack_trace"]))  # 3 lines + the "Caused by"

    def test_message_on_next_line_and_logger_tag(self):
        second = self.records[1]
        self.assertEqual("PolicyService:2030", second["logger"])
        self.assertEqual("java.lang.IllegalStateException: bad state", second["message"])

    def test_signature(self):
        self.assertEqual("SQLException@Repo.find", signature(self.records[0]))
        self.assertEqual("IllegalStateException@Policy.run", signature(self.records[1]))


if __name__ == "__main__":
    unittest.main()
