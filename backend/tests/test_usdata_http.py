"""HTTP 基础设施单测。限速与鉴权校验全部离线可测（注入假时钟）。"""
import pytest

from usdata import http as uh


def test_rate_limiter_spaces_calls_with_fake_clock():
    """8 req/s → 相邻两次 acquire 至少间隔 0.125s。用假时钟验证，不真的 sleep。"""
    clock = [0.0]
    slept: list[float] = []

    def fake_now():
        return clock[0]

    def fake_sleep(sec):
        slept.append(sec)
        clock[0] += sec

    rl = uh.RateLimiter(8.0, now=fake_now, sleep=fake_sleep)
    rl.acquire()          # 首次不等待
    rl.acquire()          # 第二次需补足 0.125s
    assert slept == pytest.approx([0.125], abs=1e-6)


def test_rate_limiter_no_sleep_when_enough_time_passed():
    clock = [0.0]
    slept: list[float] = []
    rl = uh.RateLimiter(8.0, now=lambda: clock[0],
                        sleep=lambda s: slept.append(s))
    rl.acquire()
    clock[0] = 10.0       # 已过去远超间隔
    rl.acquire()
    assert slept == []


def test_sec_user_agent_requires_env(monkeypatch):
    monkeypatch.delenv("SEC_CONTACT", raising=False)
    with pytest.raises(uh.MissingContact):
        uh.sec_user_agent()


def test_sec_user_agent_rejects_missing_email(monkeypatch):
    monkeypatch.setenv("SEC_CONTACT", "Some Name")
    with pytest.raises(uh.MissingContact):
        uh.sec_user_agent()


def test_sec_user_agent_accepts_name_and_email(monkeypatch):
    monkeypatch.setenv("SEC_CONTACT", "Jane Doe jane@example.com")
    assert uh.sec_user_agent() == "Jane Doe jane@example.com"


def test_sec_user_agent_strips_whitespace(monkeypatch):
    monkeypatch.setenv("SEC_CONTACT", "  Jane Doe jane@example.com  ")
    assert uh.sec_user_agent() == "Jane Doe jane@example.com"
