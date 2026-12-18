import tkinter as tk
from pathlib import Path
from tkinter import ttk

import httpx

from dotenv import dotenv_values

from live import configure

ENV = Path(__file__).with_name(".env")
NAME = "@" + (dotenv_values(ENV).get("BOT_USERNAME") or "?").lstrip("@")

root = tk.Tk()
root.title(f"Instagram DM agent · {NAME} 연결")
box = ttk.Frame(root, padding=22)
box.pack()
ttk.Label(
    box,
    text=f"{NAME} 전용  |  이 PC의 .env에 저장",
    font=("Malgun Gothic", 12, "bold"),
).pack(anchor="w")
fields = []
for label in [
    "1. 액세스 토큰  ·  Instagram API > 액세스 토큰 생성",
    "2. 앱 시크릿  ·  Meta 앱 > 앱 설정 > 기본 설정",
]:
    ttk.Label(box, text=label).pack(anchor="w", pady=(14, 4))
    field = ttk.Entry(box, show="*", width=55)
    field.pack()
    fields.append(field)
status = ttk.Label(
    box, text="토큰은 Meta에만 전송됩니다. 앱 시크릿은 로컬에만 저장됩니다."
)
status.pack(pady=12)


def save():
    try:
        with httpx.Client(timeout=10, trust_env=False) as client:
            configure(
                client,
                ENV,
                fields[1].get().strip(),
                fields[0].get().strip(),
            )
    except httpx.HTTPStatusError as e:
        status.configure(
            text=f"Meta 응답 {e.response.status_code} · 토큰과 권한을 확인하세요."
        )
    except (ValueError, KeyError):
        status.configure(text=f"입력 형식 또는 계정 불일치 · {NAME}만 선택하세요.")
    except (OSError, httpx.HTTPError):
        status.configure(
            text="연결 또는 저장 오류 · 네트워크와 파일 권한을 확인하세요."
        )
    else:
        for entry in fields:
            entry.delete(0, "end")
        status.configure(text=f"{NAME} 확인 및 저장 완료 · 창을 닫아도 됩니다.")
        button.configure(state="disabled")


button = ttk.Button(box, text="계정 확인 후 저장", command=save)
button.pack()
root.mainloop()
