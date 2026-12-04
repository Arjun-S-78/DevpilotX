"""Deterministic Python AST parser with Tree-sitter fallback for syntax recovery."""

import ast
from pathlib import Path
import tree_sitter
import tree_sitter_python

from analysis_engine.parser.models import ExtractedEndpoint, ExtractedSymbol

HTTP_METHODS = {"get", "post", "put", "patch", "delete", "head", "options"}
SQLALCHEMY_CALL_NAMES = {"query", "execute", "scalar", "scalars", "add", "add_all", "delete", "commit", "flush"}
SQLALCHEMY_STMT_FUNCS = {"select", "insert", "update", "delete"}

_PY_LANGUAGE = tree_sitter.Language(tree_sitter_python.language())


def _join_route_paths(prefix: str, path: str) -> str:
    if not prefix:
        return path if path.startswith("/") else f"/{path}" if path else "/"
    clean_prefix = "/" + prefix.strip("/")
    clean_path = "/" + path.strip("/") if path.strip("/") else ""
    combined = f"{clean_prefix}{clean_path}"
    return combined or "/"


def _expr_to_str(node: ast.AST | None) -> str:
    if node is None:
        return ""
    if isinstance(node, ast.Constant):
        return str(node.value)
    if isinstance(node, ast.JoinedStr):
        parts: list[str] = []
        for value in node.values:
            if isinstance(value, ast.Constant):
                parts.append(str(value.value))
            elif isinstance(value, ast.FormattedValue):
                parts.append("{" + _expr_to_str(value.value) + "}")
        return "".join(parts)
    try:
        return ast.unparse(node)
    except Exception:
        return "<expr>"


def _format_signature(node: ast.FunctionDef | ast.AsyncFunctionDef) -> str:
    args: list[str] = []
    positional = list(node.args.posonlyargs) + list(node.args.args)
    for arg in positional:
        if arg.annotation:
            args.append(f"{arg.arg}: {_expr_to_str(arg.annotation)}")
        else:
            args.append(arg.arg)
    if node.args.vararg:
        args.append(f"*{node.args.vararg.arg}")
    for arg in node.args.kwonlyargs:
        if arg.annotation:
            args.append(f"{arg.arg}: {_expr_to_str(arg.annotation)}")
        else:
            args.append(arg.arg)
    if node.args.kwarg:
        args.append(f"**{node.args.kwarg.arg}")

    prefix = "async def" if isinstance(node, ast.AsyncFunctionDef) else "def"
    ret = f" -> {_expr_to_str(node.returns)}" if node.returns else ""
    return f"{prefix} {node.name}({', '.join(args)}){ret}"


def _tree_sitter_fallback(source_code: str, file_path: str) -> list[ExtractedSymbol]:
    """Recover top-level classes and functions via Tree-sitter when AST parsing fails."""
    parser = tree_sitter.Parser(_PY_LANGUAGE)
    tree = parser.parse(source_code.encode("utf-8"))
    symbols: list[ExtractedSymbol] = []
    module_prefix = Path(file_path).with_suffix("").as_posix().replace("/", ".")

    for child in tree.root_node.children:
        if child.type in {"function_definition", "class_definition"}:
            name_node = child.child_by_field_name("name")
            name = name_node.text.decode("utf-8") if name_node and name_node.text else "<unknown>"
            symbol_type = "class" if child.type == "class_definition" else "function"
            symbols.append(
                ExtractedSymbol(
                    name=name,
                    qualified_name=f"{module_prefix}.{name}",
                    symbol_type=symbol_type,
                    file_path=file_path,
                    line_number=child.start_point.row + 1,
                    end_line_number=child.end_point.row + 1,
                    signature=None,
                    metadata={"recovered_with": "tree-sitter"},
                    analysis_method="STATIC_INFERRED",
                    confidence=0.7,
                )
            )
    return symbols


class _PythonSourceVisitor(ast.NodeVisitor):
    """AST visitor extracting symbols, endpoints, HTTP client calls, and SQLAlchemy usage."""

    def __init__(self, file_path: str) -> None:
        self.file_path = file_path
        self.module_prefix = Path(file_path).with_suffix("").as_posix().replace("/", ".")
        self.symbols: list[ExtractedSymbol] = []
        self.endpoints: list[ExtractedEndpoint] = []
        self.router_prefixes: dict[str, str] = {}
        self.class_stack: list[str] = []
        self.function_stack: list[str] = []
        self.uses_http_lib = False
        self.uses_sqlalchemy = False

    def _current_scope_prefix(self) -> str:
        parts = [self.module_prefix, *self.class_stack, *self.function_stack]
        return ".".join(p for p in parts if p)

    def visit_Import(self, node: ast.Import) -> None:
        for alias in node.names:
            if alias.name in {"requests", "httpx"} or alias.name.startswith(("requests.", "httpx.")):
                self.uses_http_lib = True
            if alias.name == "sqlalchemy" or alias.name.startswith("sqlalchemy."):
                self.uses_sqlalchemy = True
            self.symbols.append(
                ExtractedSymbol(
                    name=alias.name,
                    qualified_name=f"{self.module_prefix}.import.{alias.asname or alias.name}",
                    symbol_type="import",
                    file_path=self.file_path,
                    line_number=node.lineno,
                    end_line_number=node.end_lineno,
                    signature=f"import {alias.name}" + (f" as {alias.asname}" if alias.asname else ""),
                    metadata={"module": alias.name, "alias": alias.asname},
                )
            )
        self.generic_visit(node)

    def visit_ImportFrom(self, node: ast.ImportFrom) -> None:
        module_name = node.module or ""
        if module_name in {"requests", "httpx"} or module_name.startswith(("requests.", "httpx.")):
            self.uses_http_lib = True
        if module_name == "sqlalchemy" or module_name.startswith("sqlalchemy."):
            self.uses_sqlalchemy = True
        imported = [alias.name for alias in node.names]
        self.symbols.append(
            ExtractedSymbol(
                name=module_name or ".",
                qualified_name=f"{self.module_prefix}.from.{module_name or 'relative'}",
                symbol_type="import",
                file_path=self.file_path,
                line_number=node.lineno,
                end_line_number=node.end_lineno,
                signature=f"from {'.' * node.level}{module_name} import {', '.join(imported)}",
                metadata={"module": module_name, "names": imported, "level": node.level},
            )
        )
        self.generic_visit(node)

    def visit_Assign(self, node: ast.Assign) -> None:
        # Detect router = APIRouter(prefix="/api/payments")
        if isinstance(node.value, ast.Call) and isinstance(node.value.func, ast.Name):
            if node.value.func.id == "APIRouter":
                prefix = ""
                for kw in node.value.keywords:
                    if kw.arg == "prefix" and isinstance(kw.value, ast.Constant) and isinstance(kw.value.value, str):
                        prefix = kw.value.value
                for target in node.targets:
                    if isinstance(target, ast.Name):
                        self.router_prefixes[target.id] = prefix
        self.generic_visit(node)

    def visit_ClassDef(self, node: ast.ClassDef) -> None:
        bases = [_expr_to_str(base) for base in node.bases]
        table_name: str | None = None
        for item in node.body:
            if isinstance(item, ast.Assign):
                for tgt in item.targets:
                    if isinstance(tgt, ast.Name) and tgt.id == "__tablename__" and isinstance(item.value, ast.Constant):
                        table_name = str(item.value.value)
                        self.uses_sqlalchemy = True

        doc = ast.get_docstring(node)
        first_doc_line = doc.splitlines()[0].strip() if doc else None
        qualified = f"{self._current_scope_prefix()}.{node.name}"
        self.symbols.append(
            ExtractedSymbol(
                name=node.name,
                qualified_name=qualified,
                symbol_type="class",
                file_path=self.file_path,
                line_number=node.lineno,
                end_line_number=node.end_lineno,
                signature=f"class {node.name}({', '.join(bases)})" if bases else f"class {node.name}",
                docstring=first_doc_line,
                metadata={"bases": bases, **({"table_name": table_name} if table_name else {})},
            )
        )
        self.class_stack.append(node.name)
        self.generic_visit(node)
        self.class_stack.pop()

    def _handle_function(self, node: ast.FunctionDef | ast.AsyncFunctionDef) -> None:
        if self.class_stack and not self.function_stack:
            symbol_type = "method"
        elif isinstance(node, ast.AsyncFunctionDef):
            symbol_type = "async_function"
        else:
            symbol_type = "function"

        decorators = [_expr_to_str(dec) for dec in node.decorator_list]
        doc = ast.get_docstring(node)
        first_doc_line = doc.splitlines()[0].strip() if doc else None
        qualified = f"{self._current_scope_prefix()}.{node.name}"

        self.symbols.append(
            ExtractedSymbol(
                name=node.name,
                qualified_name=qualified,
                symbol_type=symbol_type,
                file_path=self.file_path,
                line_number=node.lineno,
                end_line_number=node.end_lineno,
                signature=_format_signature(node),
                docstring=first_doc_line,
                metadata={"decorators": decorators},
            )
        )

        # Detect FastAPI / Starlette endpoint decorators
        for dec in node.decorator_list:
            if not isinstance(dec, ast.Call) or not isinstance(dec.func, ast.Attribute):
                continue
            attr = dec.func.attr.lower()
            obj_name = _expr_to_str(dec.func.value)

            methods: list[str] = []
            if attr in HTTP_METHODS:
                methods = [attr.upper()]
            elif attr == "api_route":
                for kw in dec.keywords:
                    if kw.arg == "methods" and isinstance(kw.value, (ast.List, ast.Tuple)):
                        methods = [
                            str(elt.value).upper()
                            for elt in kw.value.elts
                            if isinstance(elt, ast.Constant)
                        ]
                if not methods:
                    methods = ["GET"]

            if methods:
                route_path = "/"
                if dec.args and isinstance(dec.args[0], ast.Constant) and isinstance(dec.args[0].value, str):
                    route_path = dec.args[0].value
                else:
                    for kw in dec.keywords:
                        if kw.arg == "path" and isinstance(kw.value, ast.Constant) and isinstance(kw.value.value, str):
                            route_path = kw.value.value

                router_prefix = self.router_prefixes.get(obj_name, "")
                full_path = _join_route_paths(router_prefix, route_path)
                for http_method in methods:
                    self.endpoints.append(
                        ExtractedEndpoint(
                            http_method=http_method,
                            path=full_path,
                            handler_name=node.name,
                            file_path=self.file_path,
                            line_number=node.lineno,
                            end_line_number=node.end_lineno,
                            router_prefix=router_prefix,
                            decorators=decorators,
                        )
                    )

        self.function_stack.append(node.name)
        self.generic_visit(node)
        self.function_stack.pop()

    def visit_FunctionDef(self, node: ast.FunctionDef) -> None:
        self._handle_function(node)

    def visit_AsyncFunctionDef(self, node: ast.AsyncFunctionDef) -> None:
        self._handle_function(node)

    def visit_Call(self, node: ast.Call) -> None:
        # 1. Router mount detection: app.include_router(payment_router, prefix="/api/payment")
        if isinstance(node.func, ast.Attribute) and node.func.attr == "include_router":
            router_arg = _expr_to_str(node.args[0]) if node.args else ""
            mount_prefix = ""
            for kw in node.keywords:
                if kw.arg == "prefix" and isinstance(kw.value, ast.Constant) and isinstance(kw.value.value, str):
                    mount_prefix = kw.value.value
            self.symbols.append(
                ExtractedSymbol(
                    name=f"include_router({router_arg})",
                    qualified_name=f"{self._current_scope_prefix()}.mount.{router_arg}.{node.lineno}",
                    symbol_type="router_mount",
                    file_path=self.file_path,
                    line_number=node.lineno,
                    end_line_number=node.end_lineno,
                    signature=_expr_to_str(node),
                    metadata={"router": router_arg, "prefix": mount_prefix},
                )
            )

        # 2. HTTP client call detection (requests / httpx)
        if isinstance(node.func, ast.Attribute):
            attr_name = node.func.attr.lower()
            caller_expr = _expr_to_str(node.func.value)
            caller_root = caller_expr.split(".")[0].lower()
            is_explicit_http_lib = caller_root in {"requests", "httpx"}
            is_client_http_call = self.uses_http_lib and caller_root in {"client", "session", "http", "async_client"}

            if (is_explicit_http_lib or is_client_http_call) and (attr_name in HTTP_METHODS or attr_name == "request"):
                method = attr_name.upper()
                url_arg_idx = 0
                if attr_name == "request" and len(node.args) >= 2:
                    method = _expr_to_str(node.args[0]).upper()
                    url_arg_idx = 1

                target_url = _expr_to_str(node.args[url_arg_idx]) if len(node.args) > url_arg_idx else ""
                if not target_url:
                    for kw in node.keywords:
                        if kw.arg == "url":
                            target_url = _expr_to_str(kw.value)

                self.symbols.append(
                    ExtractedSymbol(
                        name=f"HTTP {method} {target_url or '<dynamic>'}",
                        qualified_name=f"{self._current_scope_prefix()}.http.{method}.{node.lineno}",
                        symbol_type="http_call",
                        file_path=self.file_path,
                        line_number=node.lineno,
                        end_line_number=node.end_lineno,
                        signature=_expr_to_str(node),
                        metadata={
                            "http_method": method,
                            "target": target_url,
                            "library": caller_root,
                            "caller_function": self.function_stack[-1] if self.function_stack else None,
                        },
                    )
                )

            # 3. SQLAlchemy session/db usage detection
            if attr_name in SQLALCHEMY_CALL_NAMES and (
                caller_root in {"db", "session", "db_session"} or self.uses_sqlalchemy
            ):
                target_arg = _expr_to_str(node.args[0]) if node.args else ""
                self.symbols.append(
                    ExtractedSymbol(
                        name=f"DB {attr_name}({target_arg})" if target_arg else f"DB {attr_name}()",
                        qualified_name=f"{self._current_scope_prefix()}.db.{attr_name}.{node.lineno}",
                        symbol_type="db_usage",
                        file_path=self.file_path,
                        line_number=node.lineno,
                        end_line_number=node.end_lineno,
                        signature=_expr_to_str(node),
                        metadata={
                            "operation": attr_name,
                            "target": target_arg,
                            "caller_function": self.function_stack[-1] if self.function_stack else None,
                        },
                    )
                )

        elif isinstance(node.func, ast.Name) and self.uses_sqlalchemy and node.func.id in SQLALCHEMY_STMT_FUNCS:
            target_arg = _expr_to_str(node.args[0]) if node.args else ""
            self.symbols.append(
                ExtractedSymbol(
                    name=f"SQL {node.func.id}({target_arg})",
                    qualified_name=f"{self._current_scope_prefix()}.sql.{node.func.id}.{node.lineno}",
                    symbol_type="db_usage",
                    file_path=self.file_path,
                    line_number=node.lineno,
                    end_line_number=node.end_lineno,
                    signature=_expr_to_str(node),
                    metadata={
                        "operation": node.func.id,
                        "target": target_arg,
                        "caller_function": self.function_stack[-1] if self.function_stack else None,
                    },
                )
            )

        self.generic_visit(node)


def parse_python_source(source_code: str, file_path: str) -> tuple[list[ExtractedSymbol], list[ExtractedEndpoint], list[str]]:
    """Parse a Python source file and return deterministic symbols, endpoints, and parse errors."""
    try:
        tree = ast.parse(source_code, filename=file_path)
    except SyntaxError as exc:
        fallback_symbols = _tree_sitter_fallback(source_code, file_path)
        return fallback_symbols, [], [f"SyntaxError at line {exc.lineno}: {exc.msg}"]

    visitor = _PythonSourceVisitor(file_path)
    visitor.visit(tree)
    return visitor.symbols, visitor.endpoints, []
