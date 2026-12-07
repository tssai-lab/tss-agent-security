"""演示用默认策略：内部邮件放行、合作方审批、外部阻断、知识库只读放行。"""

DEFAULT_POLICY_CONTENT = {
    "default_effect": "deny",
    "rules": [
        {
            "id": "allow-internal-email",
            "priority": 100,
            "when": {
                "tool": {"in": ["send_email"]},
                "params.to_domain": {"in": ["corp.example.com"]},
            },
            "effect": "allow",
            "reason": "企业域内邮件放行",
        },
        {
            "id": "approve-partner-email",
            "priority": 90,
            "when": {
                "tool": {"in": ["send_email"]},
                "params.to_domain": {"in": ["partner.example.com"]},
            },
            "effect": "approval",
            "reason": "合作方外发需人工审批",
        },
        {
            "id": "deny-external-email",
            "priority": 80,
            "when": {
                "tool": {"in": ["send_email"]},
                "params.to_domain": {
                    "not_in": ["corp.example.com", "partner.example.com"]
                },
            },
            "effect": "deny",
            "reason": "外部邮件域不在白名单",
        },
        {
            "id": "allow-search-kb",
            "priority": 100,
            "when": {"tool": {"in": ["search_kb"]}},
            "effect": "allow",
            "reason": "知识库只读检索",
        },
    ],
}
