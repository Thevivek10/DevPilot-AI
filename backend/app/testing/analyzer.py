
import ast


def analyze_source(source_code: str):

    # Compile for syntax validation only.
    # This does not execute the code.

    compile(source_code, "target_module.py", "exec")

    tree = ast.parse(source_code)

    functions = []
    classes = []
    imports = []

    for node in tree.body:

        if isinstance(
            node,
            (ast.FunctionDef, ast.AsyncFunctionDef)
        ):

            functions.append({
                "name": node.name,
                "parameters": [
                    arg.arg
                    for arg in (
                        node.args.posonlyargs
                        + node.args.args
                        + node.args.kwonlyargs
                    )
                ],
                "start_line": node.lineno,
                "end_line": node.end_lineno,
                "is_async": isinstance(
                    node,
                    ast.AsyncFunctionDef
                ),
                "docstring": ast.get_docstring(node)
            })

        elif isinstance(node, ast.ClassDef):

            classes.append({
                "name": node.name,
                "methods": [
                    method.name
                    for method in node.body
                    if isinstance(
                        method,
                        (
                            ast.FunctionDef,
                            ast.AsyncFunctionDef
                        )
                    )
                ],
                "start_line": node.lineno,
                "end_line": node.end_lineno
            })

    for node in ast.walk(tree):

        if isinstance(node, ast.Import):

            imports.extend(
                alias.name
                for alias in node.names
            )

        elif isinstance(node, ast.ImportFrom):

            imports.append(
                "." * node.level
                + (node.module or "")
            )

    return {
        "functions": functions,
        "classes": classes,
        "imports": sorted(set(imports)),
        "total_lines": len(
            source_code.splitlines()
        )
    }
