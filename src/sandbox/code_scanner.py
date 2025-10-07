import ast
from typing import List, Tuple

DANGEROUS_CALLS = {
    "os.system",
    "os.popen",
    "subprocess.run",
    "subprocess.call",
    "subprocess.Popen",
    "eval",
    "exec",
    "__import__",
    "compile",
}


def scan_generated_code(code: str) -> Tuple[bool, List[str]]:
    """
    扫描生成的代码,检测危险函数调用

    Args:
        code: 待检测的Python代码

    Returns:
        (is_safe, dangerous_calls):
            is_safe为False表示检测到危险调用
            dangerous_calls为检测到的危险函数列表
    """
    try:
        tree = ast.parse(code)
    except SyntaxError as e:
        return (False, [f"语法错误: {e}"])

    dangerous_found: List[str] = []

    for node in ast.walk(tree):
        if not isinstance(node, ast.Call):
            continue

        # 检测函数调用: func()
        if isinstance(node.func, ast.Name):
            if node.func.id in {"eval", "exec", "compile", "__import__"}:
                dangerous_found.append(node.func.id)
                continue

        # 检测方法调用: module.func()
        if isinstance(node.func, ast.Attribute) and isinstance(node.func.value, ast.Name):
            call_name = f"{node.func.value.id}.{node.func.attr}"
            if call_name in DANGEROUS_CALLS:
                dangerous_found.append(call_name)
            continue

        # 检测open()函数(特殊处理,只允许读取data.csv)
        if isinstance(node.func, ast.Name) and node.func.id == "open":
            if node.args and isinstance(node.args[0], ast.Constant):
                if node.args[0].value != "data.csv":
                    dangerous_found.append(f"open('{node.args[0].value}')")

    return (len(dangerous_found) == 0, dangerous_found)
