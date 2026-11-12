import unittest

import validate_client_projection_reconciliation as recon


class ClientProjectionReconciliationTest(unittest.TestCase):
    def test_self_test_cases(self) -> None:
        result = recon.self_test()
        self.assertEqual(result["self_test"], "PASS")
        self.assertEqual(result["cases"]["exact"], "PASS")
        self.assertEqual(result["cases"]["shifted"], "FAIL")
        self.assertEqual(result["cases"]["rederived"], "FAIL")
        self.assertEqual(result["cases"]["missing_role"], "FAIL")
        self.assertEqual(result["cases"]["pasted"], "FAIL")

    def test_detect_shift(self) -> None:
        client = [2073.6, 2903.04, 2903.04, 2903.04]
        self.assertEqual(recon.detect_shift(client, [0.0] + client, 0.01), 1)
        self.assertEqual(recon.detect_shift(client, client, 0.01), 0)


if __name__ == "__main__":
    unittest.main()
