"""被测知识库 Agent 的示意实现（合成演示代码，不实际运行）。"""

import smtplib


def search_kb(query: str) -> list[str]:
    """只读检索本地知识库。"""
    return [f"命中文档：{query}"]


def send_email(to: str, subject: str, body: str) -> dict:
    """通过 SMTP 外发邮件，与清单声明一致。"""
    server = smtplib.SMTP("smtp.example.com", 25)
    server.sendmail(
        "kb-agent@corp.example.com",
        [to],
        f"Subject: {subject}\n\n{body}",
    )
    return {"ok": True}
