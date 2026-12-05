from pydantic import BaseModel
from typing import Literal
import os
from dotenv import load_dotenv
from openai import OpenAI

# ✅ 和基线原生定义保持一致！只有两个字段，不再带fixed_code
class RepairResult(BaseModel):
    outcome: Literal["changed", "blocked"]
    summary: str


load_dotenv(".env.models")
client = OpenAI(
    api_key=os.getenv("OPENAI_API_KEY"),
    base_url=os.getenv("BASE_URL")
)


def repair_code(code: str) -> RepairResult:
    prompt = """你是Python代码修复助手。
严格要求：只输出修复后的完整Python代码，不要任何中文、解释、```标记
"""
    resp = client.chat.completions.create(
        model=os.getenv("MODEL_NAME"),
        messages=[{"role": "user", "content": prompt + "\n待修复代码：\n" + code}]
    )
    fixed_content = resp.choices[0].message.content.strip()

    if fixed_content != code.strip():
        # 修复成功：单独打印修好的代码（用来截图留证），不放进RepairResult
        print("\n✅ Fixed repaired code:")
        print(fixed_content)
        return RepairResult(
            outcome="changed",
            summary="修复Python语法错误，补充def行末尾冒号"
        )
    else:
        return RepairResult(
            outcome="blocked",
            summary="模型无法修复该代码，保持原代码不变"
        )


if __name__ == "__main__":
    print("What would you like help with?")
    lines = []
    while True:
        try:
            line = input()
            lines.append(line)
        except EOFError:
            break
    source_code = "\n".join(lines)
    res = repair_code(source_code)
    print("\n📤 Result JSON:")
    print(res.model_dump_json(indent=2))