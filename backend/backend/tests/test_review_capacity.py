import asyncio
import io

import pytest

from app.routers.review import UploadTooLargeError, _copy_upload_to_path
from app.services.review_capacity import ReviewCapacity, ReviewCapacityError


def test_copy_upload_streams_and_enforces_limit(tmp_path):
    target = tmp_path / "ok.docx"
    size = _copy_upload_to_path(io.BytesIO(b"a" * 2048), target, 4096)
    assert size == 2048
    assert target.read_bytes() == b"a" * 2048

    too_large = tmp_path / "large.docx"
    with pytest.raises(UploadTooLargeError):
        _copy_upload_to_path(io.BytesIO(b"b" * 4097), too_large, 4096)
    assert not too_large.exists()


def test_review_capacity_is_bounded():
    asyncio.run(_assert_review_capacity_is_bounded())


async def _assert_review_capacity_is_bounded():
    capacity = ReviewCapacity(concurrency=1, queue_size=1, timeout_seconds=2)
    queued_started = asyncio.Event()

    async def queued_job():
        queued_started.set()
        async with capacity.slot():
            return True

    async with capacity.slot():
        task = asyncio.create_task(queued_job())
        await queued_started.wait()
        for _ in range(20):
            if (await capacity.snapshot())["waiting"] == 1:
                break
            await asyncio.sleep(0)

        with pytest.raises(ReviewCapacityError):
            async with capacity.slot():
                pass

    assert await task is True
    assert await capacity.snapshot() == {
        "active": 0,
        "waiting": 0,
        "concurrency_limit": 1,
        "queue_limit": 1,
    }
