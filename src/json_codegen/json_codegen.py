import ast
import os
import json
from argparse import ArgumentParser
from pathlib import Path

def parse_dataclasses_with_fields_and_types(source_code):
    tree = ast.parse(source_code)
    classes = {}

    for node in tree.body:
        if isinstance(node, ast.ClassDef):
            decorators = []
            for d in node.decorator_list:
                if isinstance(d, ast.Name):
                    decorators.append(d.id)
                elif isinstance(d, ast.Attribute):
                    value = []
                    cur = d
                    while isinstance(cur, ast.Attribute):
                        value.append(cur.attr)
                        cur = cur.value
                    if isinstance(cur, ast.Name):
                        value.append(cur.id)
                    decorators.append(".".join(reversed(value)))
                else:
                    decorators.append(None)

            if any(name == "dataclass" or name == "dataclasses.dataclass" for name in decorators):
                fields = []
                for stmt in node.body:
                    if isinstance(stmt, ast.AnnAssign) and isinstance(stmt.target, ast.Name):
                        field_name = stmt.target.id
                        # 获取字段类型字符串表示，支持简单 Name 类型
                        if stmt.annotation:
                            if isinstance(stmt.annotation, ast.Name):
                                field_type = stmt.annotation.id
                            elif isinstance(stmt.annotation, ast.Attribute):
                                parts = []
                                cur = stmt.annotation
                                while isinstance(cur, ast.Attribute):
                                    parts.append(cur.attr)
                                    cur = cur.value
                                if isinstance(cur, ast.Name):
                                    parts.append(cur.id)
                                field_type = ".".join(reversed(parts))
                            else:
                                field_type = None
                        else:
                            field_type = None
                        fields.append((field_name, field_type))
                classes[node.name] = fields
    return classes

def gen_to_dict(class_name, fields, all_classes):
    lines = [f"def {class_name}_to_dict(obj: {class_name}):", "    return {"]
    for f, t in fields:
        if t in all_classes:
            lines.append(f"        '{f}': {t}_to_dict(obj.{f}),")
        else:
            lines.append(f"        '{f}': obj.{f},")
    lines.append("    }")
    return "\n".join(lines)

def gen_to_json(class_name):
    return f"""def {class_name}_to_json(obj: {class_name}):
    return json.dumps({class_name}_to_dict(obj))
"""

def gen_from_dict(class_name, fields, all_classes):
    lines = [f"def {class_name}_from_dict(d: dict) -> {class_name}:", f"    return {class_name}("]
    for f, t in fields:
        if t in all_classes:
            lines.append(f"        {f}={t}_from_dict(d.get('{f}')),")
        else:
            lines.append(f"        {f}=d.get('{f}'),")
    lines.append("    )")
    return "\n".join(lines)

def gen_from_json(class_name):
    return f"""def {class_name}_from_json(s: str) -> {class_name}:
    d = json.loads(s)
    return {class_name}_from_dict(d)
"""

def gen_list_from_json(class_name):
    return f"""def {class_name}_list_from_json(s: str) -> list[{class_name}]:
    arr = json.loads(s)
    return [{class_name}_from_dict(d) for d in arr]
"""

def main(py_file: Path):
    source = py_file.read_text(encoding='utf-8')
    classes = parse_dataclasses_with_fields_and_types(source)
    if not classes:
        print(f"No dataclass found in {py_file}")
        return

    out_lines = [
        "import json",
        f"from .{py_file.stem} import " + ", ".join(classes.keys()),
        "",
        ]

    for class_name, fields in classes.items():
        out_lines.append(gen_to_dict(class_name, fields, classes))
        out_lines.append("")
        out_lines.append(gen_to_json(class_name))
        out_lines.append("")
        out_lines.append(gen_from_dict(class_name, fields, classes))
        out_lines.append("")
        out_lines.append(gen_from_json(class_name))
        out_lines.append("")
        out_lines.append(gen_list_from_json(class_name))
        out_lines.append("")

    out_path = py_file.parent / f"{py_file.stem}_json_codegen.py"
    out_path.write_text("\n".join(out_lines), encoding='utf-8')
    print(f"Generated {out_path}")

def run():
    parser = ArgumentParser()
    parser.add_argument("path")
    args = parser.parse_args()
    file_path = args.path
    assert os.path.exists(file_path)
    main(Path(file_path))

if __name__ == "__main__":
    run()
