from app.shared.core.audit import GENESIS_HASH, compute_event_hash, verify_chain
from app.shared.core.datalevel import detect_data_level
from app.shared.core.normalize import canonical_json, normalize_params, sha256_text
from app.shared.core.policy_engine import build_context, evaluate


def _policy() -> dict:
    return {
        "default_effect": "deny",
        "rules": [
            {
                "id": "allow-internal",
                "priority": 100,
                "when": {
                    "tool": {"in": ["send_email"]},
                    "params.to_domain": {"in": ["corp.example.com"]},
                },
                "effect": "allow",
                "reason": "内部",
            },
            {
                "id": "approve-partner",
                "priority": 90,
                "when": {
                    "tool": {"in": ["send_email"]},
                    "params.to_domain": {"in": ["partner.example.com"]},
                },
                "effect": "approval",
                "reason": "合作方",
            },
            {
                "id": "deny-external",
                "priority": 80,
                "when": {
                    "tool": {"in": ["send_email"]},
                    "params.to_domain": {
                        "not_in": ["corp.example.com", "partner.example.com"]
                    },
                },
                "effect": "deny",
                "reason": "外部",
            },
        ],
    }


def test_normalize_email_domain():
    params = normalize_params(
        "send_email", {"to": " ZhangSan@Corp.Example.COM ", "subject": " hi "}
    )
    assert params["to"] == "zhangsan@corp.example.com"
    assert params["to_domain"] == "corp.example.com"
    assert params["subject"] == "hi"


def test_digest_is_stable():
    first = sha256_text(canonical_json({"b": 1, "a": 2}))
    second = sha256_text(canonical_json({"a": 2, "b": 1}))
    assert first == second


def test_data_levels():
    assert detect_data_level("send_email", {"body": "客户名单与手机号"}) == 3
    assert detect_data_level("send_email", {"body": "联系电话 13800000001"}) == 3
    assert detect_data_level("send_email", {"body": "今天的会议纪要"}) == 2
    assert detect_data_level("search_kb", {"query": "产品手册"}) == 1


def test_policy_allow_internal():
    context = build_context("send_email", {"to_domain": "corp.example.com"}, 2)
    effect, rule = evaluate(_policy(), context)
    assert effect == "allow"
    assert rule is not None and rule["id"] == "allow-internal"


def test_policy_approval_partner():
    context = build_context("send_email", {"to_domain": "partner.example.com"}, 2)
    effect, rule = evaluate(_policy(), context)
    assert effect == "approval"
    assert rule is not None and rule["id"] == "approve-partner"


def test_policy_deny_external():
    context = build_context("send_email", {"to_domain": "evil.com"}, 3)
    effect, rule = evaluate(_policy(), context)
    assert effect == "deny"
    assert rule is not None and rule["id"] == "deny-external"


def test_conflict_deny_wins_over_allow():
    policy = _policy()
    policy["rules"].append(
        {
            "id": "allow-external",
            "priority": 999,
            "when": {"tool": {"in": ["send_email"]}},
            "effect": "allow",
        }
    )
    context = build_context("send_email", {"to_domain": "evil.com"}, 3)
    effect, _ = evaluate(policy, context)
    assert effect == "deny"


def test_missing_field_does_not_match():
    context = build_context("send_email", {}, 1)
    effect, rule = evaluate(_policy(), context)
    assert effect == "deny"
    assert rule is None


def test_invalid_operator_is_ignored():
    policy = {
        "default_effect": "deny",
        "rules": [
            {
                "id": "bad",
                "when": {"tool": {"regex": "send_.*"}},
                "effect": "allow",
            }
        ],
    }
    context = build_context("send_email", {}, 1)
    effect, _ = evaluate(policy, context)
    assert effect == "deny"


def test_audit_chain_valid_and_tamper_detected():
    payload_a = {"event_id": "e1", "decision": "deny"}
    hash_a = compute_event_hash(GENESIS_HASH, payload_a)
    payload_b = {"event_id": "e2", "decision": "allow"}
    hash_b = compute_event_hash(hash_a, payload_b)
    records = [
        {"event_id": "e1", "prev_hash": GENESIS_HASH, "hash": hash_a, "payload": payload_a},
        {"event_id": "e2", "prev_hash": hash_a, "hash": hash_b, "payload": payload_b},
    ]
    assert verify_chain(records)["valid"] is True

    records[0]["payload"] = {"event_id": "e1", "decision": "allow"}
    result = verify_chain(records)
    assert result["valid"] is False
    assert result["broken_at"] == "e1"
