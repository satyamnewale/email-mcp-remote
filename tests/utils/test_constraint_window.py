from utils import constraint_window


def test_email_body_limits():
    assert constraint_window.MAX_EMAIL_BODY_BYTES == 64 * 1024

    assert (
        constraint_window.DEFAULT_DETAIL_BODY_BYTES
        == 32 * 1024
    )


def test_thread_limits():
    assert constraint_window.MAX_THREAD_BODY_BYTES == 128 * 1024
    assert constraint_window.MAX_THREAD_MESSAGES == 20


def test_mime_limits():
    assert constraint_window.MAX_MIME_DEPTH == 20
    assert constraint_window.MAX_MIME_PARTS == 100
    assert constraint_window.MAX_ATTACHMENTS_RETURNED == 50


def test_detail_limit_does_not_exceed_maximum():
    assert (
        constraint_window.DEFAULT_DETAIL_BODY_BYTES
        <= constraint_window.MAX_EMAIL_BODY_BYTES
    )


def test_thread_limit_is_larger_than_single_email_limit():
    assert (
        constraint_window.MAX_THREAD_BODY_BYTES
        >= constraint_window.MAX_EMAIL_BODY_BYTES
    )