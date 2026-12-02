import importlib
import unittest
from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock, patch

from fastapi import HTTPException


main = importlib.import_module("main")


class StageAccessPolicyTests(unittest.TestCase):
    def setUp(self):
        self.path = SimpleNamespace(current_stage=2, stages=[{}, {}, {}, {}])

    def policy(self):
        policy = getattr(main, "validate_stage_access", None)
        self.assertIsNotNone(policy, "validate_stage_access must be implemented")
        return policy

    def test_completed_and_current_stages_are_readable(self):
        policy = self.policy()
        policy(self.path, 1, operation="read")
        policy(self.path, 2, operation="read")

    def test_future_stage_read_is_forbidden(self):
        policy = self.policy()
        with self.assertRaises(HTTPException) as caught:
            policy(self.path, 3, operation="read")
        self.assertEqual(caught.exception.status_code, 403)

    def test_prepare_is_current_stage_only(self):
        policy = self.policy()
        with self.assertRaises(HTTPException) as caught:
            policy(self.path, 1, operation="prepare")
        self.assertEqual(caught.exception.status_code, 403)
        policy(self.path, 2, operation="prepare")

    def test_complete_is_current_stage_only(self):
        policy = self.policy()
        with self.assertRaises(HTTPException) as caught:
            policy(self.path, 1, operation="complete")
        self.assertEqual(caught.exception.status_code, 403)
        policy(self.path, 2, operation="complete")

    def test_out_of_range_stage_is_not_found(self):
        policy = self.policy()
        with self.assertRaises(HTTPException) as caught:
            policy(self.path, 5, operation="read")
        self.assertEqual(caught.exception.status_code, 404)


class PrepareEndpointWiringTests(unittest.IsolatedAsyncioTestCase):
    async def test_prepare_checks_access_before_generation(self):
        validate_stage_access = getattr(main, "validate_stage_access", None)
        self.assertIsNotNone(
            validate_stage_access,
            "prepare endpoint needs the stage access policy before it can be wired",
        )
        path = SimpleNamespace(current_stage=2, stages=[{}, {}], user_id=7)
        db = MagicMock()
        db.query.return_value.filter.return_value.first.return_value = path
        denied = HTTPException(status_code=403, detail="denied")

        with (
            patch.object(main, "validate_stage_access", side_effect=denied) as validate,
            patch.object(main, "compute_stage_progress") as compute,
            patch.object(main.orchestrator, "generate_resources", new=AsyncMock()) as generate,
        ):
            with self.assertRaises(HTTPException):
                await main.prepare_stage_pack(1, 1, {"user_id": 7}, db)

        validate.assert_called_once_with(path, 1, operation="prepare")
        compute.assert_not_called()
        generate.assert_not_awaited()


if __name__ == "__main__":
    unittest.main()
