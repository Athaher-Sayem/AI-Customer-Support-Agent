import ast
import re
from pathlib import Path

from .concepts import (
    CanonicalColumn,
    CanonicalForeignKey,
    CanonicalSchema,
    CanonicalTable,
)

SKIP_DIRS = {".git", "node_modules", "vendor", ".venv", "venv", "dist", "build", "__pycache__"}


def _walk_files(root: Path, patterns: list[str], *, max_size: int = 512_000):
    seen: set[Path] = set()
    for pattern in patterns:
        for path in root.glob(pattern):
            if not path.is_file() or path.is_symlink():
                continue
            if any(
                part in SKIP_DIRS or part == "migrations" and path.suffix == ".py"
                for part in path.parts
            ):
                if not (path.suffix == ".php" and "migrations" in path.parts):
                    continue
            if path in seen or path.stat().st_size > max_size:
                continue
            seen.add(path)
            yield path


def _merge_tables(existing: CanonicalSchema, extra: CanonicalSchema) -> CanonicalSchema:
    tables = {table.name.lower(): table for table in existing.tables}
    enums = dict(existing.enums)
    conflicts = list(existing.conflicts)
    for table in extra.tables:
        key = table.name.lower()
        if key not in tables:
            tables[key] = table
        else:
            current = tables[key]
            known = {column.name.lower() for column in current.columns}
            for column in table.columns:
                if column.name.lower() not in known:
                    current.columns.append(column)
            if not current.primary_key and table.primary_key:
                current.primary_key = table.primary_key
            known_fks = {(tuple(fk.columns), fk.ref_table.lower()) for fk in current.foreign_keys}
            for fk in table.foreign_keys:
                sig = (tuple(fk.columns), fk.ref_table.lower())
                if sig not in known_fks:
                    current.foreign_keys.append(fk)
    enums.update(extra.enums)
    for note in extra.conflicts:
        if note not in conflicts:
            conflicts.append(note)
    return CanonicalSchema(tables=list(tables.values()), enums=enums, conflicts=conflicts)


def _ast_name(node) -> str:
    if isinstance(node, ast.Name):
        return node.id
    if isinstance(node, ast.Attribute):
        parent = _ast_name(node.value)
        return f"{parent}.{node.attr}" if parent else node.attr
    return ""


def _const(node):
    if isinstance(node, ast.Constant):
        return node.value
    return None


def _kwarg(call: ast.Call, name: str):
    for keyword in call.keywords:
        if keyword.arg == name:
            return keyword.value
    return None


def _nullable(call: ast.Call) -> bool:
    value = _const(_kwarg(call, "null"))
    return bool(value)


def parse_django_models(repo_dir: str | Path) -> CanonicalSchema:
    root = Path(repo_dir)
    tables: dict[str, CanonicalTable] = {}
    for path in _walk_files(root, ["**/models.py"]):
        relative = path.relative_to(root)
        if any(part in {"migrations", "tests", "tests.py"} for part in relative.parts):
            continue
        try:
            tree = ast.parse(path.read_text(encoding="utf-8", errors="ignore"))
        except SyntaxError:
            continue
        app_label = relative.parts[-2] if len(relative.parts) >= 2 else "app"
        for node in tree.body:
            if not isinstance(node, ast.ClassDef):
                continue
            bases = [_ast_name(base) for base in node.bases]
            if not any(base.endswith("Model") for base in bases):
                continue
            table_name = f"{app_label}_{node.name.lower()}"
            for statement in node.body:
                if not isinstance(statement, ast.ClassDef) or statement.name != "Meta":
                    continue
                for meta_statement in statement.body:
                    if (
                        isinstance(meta_statement, ast.Assign)
                        and len(meta_statement.targets) == 1
                        and isinstance(meta_statement.targets[0], ast.Name)
                        and meta_statement.targets[0].id == "db_table"
                    ):
                        db_table_value = _const(meta_statement.value)
                        if isinstance(db_table_value, str) and db_table_value:
                            table_name = db_table_value
            columns: list[CanonicalColumn] = []
            primary_key: list[str] = []
            foreign_keys: list[CanonicalForeignKey] = []
            for statement in node.body:
                if (
                    not isinstance(statement, ast.Assign)
                    or len(statement.targets) != 1
                    or not isinstance(statement.targets[0], ast.Name)
                    or not isinstance(statement.value, ast.Call)
                ):
                    continue
                field_name = statement.targets[0].id
                call = statement.value
                field_class = (_ast_name(call.func) or "").split(".")[-1]
                db_table = _const(_kwarg(call, "db_table"))
                if db_table:
                    table_name = str(db_table)
                if field_class in ("AutoField", "BigAutoField", "SmallAutoField"):
                    columns.append(
                        CanonicalColumn(name="id", type="integer", nullable=False, primary_key=True)
                    )
                    primary_key.append("id")
                    continue
                if field_class in ("ForeignKey", "OneToOneField"):
                    target = _const(call.args[0]) if call.args else _const(_kwarg(call, "to"))
                    target = str(target or "")
                    column_name = str(_const(_kwarg(call, "db_column")) or f"{field_name}_id")
                    columns.append(
                        CanonicalColumn(name=column_name, type="integer", nullable=_nullable(call))
                    )
                    if target.lower() == "self":
                        ref_table = table_name
                    elif "." in target:
                        ref_table = f"{target.split('.')[0]}_{target.split('.')[1].lower()}"
                    else:
                        ref_table = f"{app_label}_{target.lower()}"
                    foreign_keys.append(
                        CanonicalForeignKey(columns=[column_name], ref_table=ref_table)
                    )
                    continue
                type_map = {
                    "CharField": "text",
                    "EmailField": "text",
                    "SlugField": "text",
                    "URLField": "text",
                    "FileField": "text",
                    "ImageField": "text",
                    "TextField": "text",
                    "IntegerField": "integer",
                    "BigIntegerField": "integer",
                    "PositiveIntegerField": "integer",
                    "PositiveSmallIntegerField": "integer",
                    "SmallIntegerField": "integer",
                    "DecimalField": "decimal",
                    "FloatField": "decimal",
                    "BooleanField": "boolean",
                    "DateTimeField": "timestamp",
                    "DateField": "date",
                    "JSONField": "json",
                }
                if field_class not in type_map:
                    continue
                column_name = str(_const(_kwarg(call, "db_column")) or field_name)
                is_pk = bool(_const(_kwarg(call, "primary_key")))
                columns.append(
                    CanonicalColumn(
                        name=column_name,
                        type=type_map[field_class],
                        nullable=_nullable(call) and not is_pk,
                        primary_key=is_pk,
                        unique=bool(_const(_kwarg(call, "unique"))),
                    )
                )
                if is_pk:
                    primary_key.append(column_name)
            if not any(column.primary_key for column in columns):
                if not any(column.name.lower() == "id" for column in columns):
                    columns.insert(
                        0,
                        CanonicalColumn(
                            name="id", type="integer", nullable=False, primary_key=True
                        ),
                    )
                primary_key = ["id"]
            key = table_name.lower()
            if key in tables:
                existing = tables[key]
                known = {column.name.lower() for column in existing.columns}
                existing.columns.extend(c for c in columns if c.name.lower() not in known)
                existing.foreign_keys.extend(foreign_keys)
                if not existing.primary_key:
                    existing.primary_key = primary_key
            else:
                tables[key] = CanonicalTable(
                    name=table_name,
                    columns=columns,
                    primary_key=primary_key,
                    foreign_keys=foreign_keys,
                )
    return CanonicalSchema(tables=list(tables.values()))


def parse_prisma(path: str | Path) -> CanonicalSchema:
    text = Path(path).read_text(encoding="utf-8", errors="ignore")
    enums = {}
    for match in re.finditer(r"enum\s+(\w+)\s*\{([^}]*)\}", text, re.S):
        values = [token for token in re.split(r"\s+", match.group(2).strip()) if token]
        enums[match.group(1)] = values
    models: dict[str, dict] = {}
    for match in re.finditer(r"model\s+(\w+)\s*\{(.*?)\n\}", text, re.S):
        name, body = match.group(1), match.group(2)
        table_match = re.search(r'@@map\(\s*"([^"]+)"\s*\)', body)
        table_name = table_match.group(1) if table_match else name
        fields = []
        for raw_line in body.splitlines():
            line = raw_line.strip()
            if not line or line.startswith("@@") or line.startswith("//"):
                continue
            tokens = line.split()
            if len(tokens) < 2:
                continue
            field_name, raw_type = tokens[0], tokens[1]
            rest = line[len(field_name) + len(tokens[1]) :]
            is_list = raw_type.endswith("[]")
            clean_type = raw_type.rstrip("?").replace("[]", "")
            is_optional = raw_type.endswith("?")
            fields.append((field_name, clean_type, is_list, is_optional, rest))
        models[name] = {"table": table_name, "fields": fields}

    def ref_table(type_name: str) -> str:
        return models[type_name]["table"] if type_name in models else type_name

    scalar_map = {
        "String": "text",
        "Int": "integer",
        "BigInt": "integer",
        "Decimal": "decimal",
        "Float": "decimal",
        "Boolean": "boolean",
        "DateTime": "timestamp",
        "Json": "json",
        "Bytes": "bytea",
    }
    tables = []
    for _model_name, meta in models.items():
        columns: list[CanonicalColumn] = []
        primary_key: list[str] = []
        foreign_keys: list[CanonicalForeignKey] = []
        for field_name, field_type, is_list, is_optional, rest in meta["fields"]:
            if field_type in models:
                fields_match = re.search(r"fields:\s*\[([^\]]*)\]", rest)
                if fields_match:
                    columns_local = [
                        c.strip() for c in fields_match.group(1).split(",") if c.strip()
                    ]
                    ref_match = re.search(r"references:\s*\[([^\]]*)\]", rest)
                    ref_cols = (
                        [c.strip() for c in ref_match.group(1).split(",") if c.strip()]
                        if ref_match
                        else []
                    )
                    foreign_keys.append(
                        CanonicalForeignKey(
                            columns=columns_local,
                            ref_table=ref_table(field_type),
                            ref_columns=ref_cols,
                        )
                    )
                continue
            if is_list:
                continue
            map_match = re.search(r'@map\(\s*"([^"]+)"\s*\)', rest)
            column_name = map_match.group(1) if map_match else field_name
            column_type = (
                "enum" if field_type in enums else scalar_map.get(field_type, field_type.lower())
            )
            is_pk = "@id" in rest
            default_match = re.search(r"@default\(([^)]*)\)", rest)
            columns.append(
                CanonicalColumn(
                    name=column_name,
                    type=column_type,
                    nullable=is_optional and not is_pk,
                    primary_key=is_pk,
                    unique="@unique" in rest,
                    default=default_match.group(1)[:50] if default_match else None,
                )
            )
            if is_pk:
                primary_key.append(column_name)
        tables.append(
            CanonicalTable(
                name=meta["table"],
                columns=columns,
                primary_key=primary_key,
                foreign_keys=foreign_keys,
            )
        )
    return CanonicalSchema(tables=tables, enums=enums)


def _handle_sql_item(item, columns, primary_key, foreign_keys):
    from sqlglot import exp

    if isinstance(item, exp.ColumnDef):
        name = item.name
        kind = item.args.get("kind")
        column_type = (kind.sql() if kind is not None else "text").lower()
        nullable = True
        pk = False
        unique = False
        default = None
        for constraint in item.constraints or []:
            kind_node = getattr(constraint, "kind", constraint)
            constraint_name = type(kind_node).__name__
            if constraint_name == "PrimaryKeyColumnConstraint":
                pk = True
                nullable = False
            elif constraint_name == "NotNullColumnConstraint":
                nullable = False
            elif constraint_name == "UniqueColumnConstraint":
                unique = True
            elif constraint_name == "DefaultColumnConstraint":
                default = constraint.sql()[:50]
            elif constraint_name == "Reference":
                target = kind_node.this
                if isinstance(target, exp.Schema):
                    ref_table = (
                        target.this.name if hasattr(target.this, "name") else str(target.this)
                    )
                    ref_cols = [expr.name for expr in target.expressions]
                    foreign_keys.append(
                        CanonicalForeignKey(
                            columns=[name], ref_table=ref_table, ref_columns=ref_cols
                        )
                    )
        columns.append(
            CanonicalColumn(
                name=name,
                type=column_type,
                nullable=nullable,
                primary_key=pk,
                unique=unique,
                default=default,
            )
        )
        if pk:
            primary_key.append(name)
    elif isinstance(item, exp.PrimaryKey):
        primary_key.extend(expr.name for expr in item.expressions)
    elif isinstance(item, exp.ForeignKey):
        cols = [expr.name for expr in item.expressions]
        reference = item.args.get("reference")
        ref_table = ""
        ref_cols: list[str] = []
        if reference is not None:
            target = reference.this
            if isinstance(target, exp.Schema):
                ref_table = target.this.name
                ref_cols = [expr.name for expr in target.expressions]
            else:
                ref_table = getattr(target, "name", "")
        foreign_keys.append(
            CanonicalForeignKey(columns=cols, ref_table=ref_table, ref_columns=ref_cols)
        )
    elif isinstance(item, exp.Constraint):
        for inner in item.expressions or []:
            _handle_sql_item(inner, columns, primary_key, foreign_keys)


def parse_sql_files(paths) -> CanonicalSchema:
    from sqlglot import exp, parse

    tables = []
    enums: dict[str, list[str]] = {}
    for path in paths:
        text = Path(path).read_text(encoding="utf-8", errors="ignore")
        for match in re.finditer(
            r"CREATE\s+TYPE\s+(\w+)\s+AS\s+ENUM\s*\(([^)]*)\)", text, re.I | re.S
        ):
            enums[match.group(1)] = [
                value.strip().strip("'") for value in match.group(2).split(",") if value.strip()
            ]
        statements = None
        fallback_statements = None
        for dialect in ("postgres", "mysql", None):
            try:
                candidate = parse(text, read=dialect)
            except Exception:  # noqa: BLE001
                continue
            if fallback_statements is None:
                fallback_statements = candidate
            has_create_table = any(
                isinstance(statement, exp.Create)
                and ((statement.args.get("kind") or "").upper()) == "TABLE"
                and isinstance(statement.this, exp.Schema)
                for statement in candidate
                if statement is not None
            )
            if has_create_table:
                statements = candidate
                break
        if statements is None:
            statements = fallback_statements
        if not statements:
            continue
        for statement in statements:
            if not isinstance(statement, exp.Create):
                continue
            if ((statement.args.get("kind") or "").upper()) != "TABLE":
                continue
            schema = statement.this
            if not isinstance(schema, exp.Schema):
                continue
            table_name = schema.this.name if hasattr(schema.this, "name") else str(schema.this)
            columns: list[CanonicalColumn] = []
            primary_key: list[str] = []
            foreign_keys: list[CanonicalForeignKey] = []

            for item in schema.expressions:
                _handle_sql_item(item, columns, primary_key, foreign_keys)
            tables.append(
                CanonicalTable(
                    name=table_name,
                    columns=columns,
                    primary_key=list(dict.fromkeys(primary_key)),
                    foreign_keys=foreign_keys,
                )
            )
    return CanonicalSchema(tables=tables, enums=enums)


LARAVEL_CREATE_RE = re.compile(
    r"Schema::create\(\s*['\"]([A-Za-z0-9_]+)['\"]\s*,\s*function\s*\([^)]*\)\s*(?:use\s*\([^)]*\)\s*)?\{(.*?)\n\s*\}\s*\);",
    re.S,
)
LARAVEL_CALL_RE = re.compile(r"\$table->(\w+)\(([^;]*?)\)([^;]*);", re.S)
LARAVEL_ENUM_RE = re.compile(r"\$table->enum\(\s*['\"]([^'\"]+)['\"]\s*,\s*\[([^\]]*)\]\s*\)(.*?);")


def parse_laravel_migrations(directory: str | Path) -> CanonicalSchema:
    root = Path(directory)
    if not root.exists():
        return CanonicalSchema()
    tables = []
    enums: dict[str, list[str]] = {}
    for path in sorted(root.glob("*.php")):
        text = path.read_text(encoding="utf-8", errors="ignore")
        for match in LARAVEL_CREATE_RE.finditer(text):
            table_name = match.group(1)
            body = match.group(2)
            columns: list[CanonicalColumn] = []
            primary_key: list[str] = []
            foreign_keys: list[CanonicalForeignKey] = []
            for enum_call in LARAVEL_ENUM_RE.finditer(body):
                column_name = enum_call.group(1)
                values = [
                    v.strip().strip("'\"") for v in enum_call.group(2).split(",") if v.strip()
                ]
                columns.append(
                    CanonicalColumn(
                        name=column_name, type="enum", nullable="->nullable()" in enum_call.group(3)
                    )
                )
                enums[f"{table_name}.{column_name}"] = values
            cleaned_body = LARAVEL_ENUM_RE.sub("", body)
            for call in LARAVEL_CALL_RE.finditer(cleaned_body):
                method = call.group(1)
                raw_args = call.group(2)
                quoted = re.search(r"['\"]([^'\"]+)['\"]", raw_args)
                argument = quoted.group(1) if quoted else raw_args.strip()
                tail = call.group(3)
                nullable = "->nullable()" in tail
                if method == "id":
                    columns.append(
                        CanonicalColumn(name="id", type="integer", nullable=False, primary_key=True)
                    )
                    primary_key.append("id")
                elif method in ("string", "char"):
                    columns.append(CanonicalColumn(name=argument, type="text", nullable=nullable))
                elif method in ("text", "mediumText", "longText"):
                    columns.append(CanonicalColumn(name=argument, type="text", nullable=nullable))
                elif method in (
                    "integer",
                    "bigInteger",
                    "unsignedBigInteger",
                    "smallInteger",
                    "tinyInteger",
                ):
                    columns.append(
                        CanonicalColumn(name=argument, type="integer", nullable=nullable)
                    )
                elif method == "decimal":
                    columns.append(
                        CanonicalColumn(name=argument, type="decimal", nullable=nullable)
                    )
                elif method == "boolean":
                    columns.append(
                        CanonicalColumn(name=argument, type="boolean", nullable=nullable)
                    )
                elif method in ("date", "dateTime", "timestamp"):
                    columns.append(
                        CanonicalColumn(name=argument, type="timestamp", nullable=nullable)
                    )
                elif method == "timestamps":
                    columns.append(
                        CanonicalColumn(name="created_at", type="timestamp", nullable=True)
                    )
                    columns.append(
                        CanonicalColumn(name="updated_at", type="timestamp", nullable=True)
                    )
                elif method == "foreignId":
                    column_name = argument if argument.endswith("_id") else f"{argument}_id"
                    base = argument[:-3] if argument.endswith("_id") else argument
                    constrained = re.search(r"constrained\(\s*['\"](\w+)['\"]", tail)
                    ref = constrained.group(1) if constrained else f"{base}s"
                    columns.append(
                        CanonicalColumn(name=column_name, type="integer", nullable=nullable)
                    )
                    foreign_keys.append(
                        CanonicalForeignKey(
                            columns=[column_name], ref_table=ref, ref_columns=["id"]
                        )
                    )
            tables.append(
                CanonicalTable(
                    name=table_name,
                    columns=columns,
                    primary_key=primary_key,
                    foreign_keys=foreign_keys,
                )
            )
    return CanonicalSchema(tables=tables, enums=enums)


SCHEMA_CANDIDATE_PATTERNS = [
    "**/models/*.js",
    "**/models/*.ts",
    "**/models/**/*.js",
    "**/models/**/*.ts",
    "**/*.model.js",
    "**/*.model.ts",
    "**/*.entity.ts",
    "**/schema.js",
    "**/schema.ts",
]
SENSITIVE_NAME_RE = re.compile(r"(^|/)(\.env|.*secret.*|.*\.pem|.*\.key)", re.I)


def extract_with_llm(file_texts: dict[str, str], llm=None) -> CanonicalSchema:
    safe_texts = {
        name: text for name, text in file_texts.items() if not SENSITIVE_NAME_RE.search(name)
    }
    if not safe_texts:
        return CanonicalSchema()
    if llm is None:
        from apps.common import llm as llm_module

        llm = llm_module.get_llm_client(session_id="asc-ingestion-schema")
    prompt = (
        "Extract database tables, columns, primary keys and relations from these schema "
        "definition files. Return only the CanonicalSchema JSON.\n"
        + "\n".join(f"--- {name} ---\n{text[:20000]}" for name, text in safe_texts.items())
    )
    try:
        response = llm.chat(
            [
                {"role": "system", "content": "Return ONLY JSON matching the schema."},
                {"role": "user", "content": prompt},
            ],
            json_schema=CanonicalSchema,
        )
        parsed = getattr(response, "parsed", None)
        if parsed is None:
            parsed = CanonicalSchema.model_validate_json(response.content or "")
        return parsed
    except Exception:  # noqa: BLE001 - LLM extraction is best-effort
        return CanonicalSchema(conflicts=["llm_extraction_unavailable"])


def extract_code_schema(repo_dir: str | Path, stack, llm=None) -> CanonicalSchema:
    root = Path(repo_dir)
    result = CanonicalSchema()
    if any(root.glob("**/models.py")):
        result = _merge_tables(result, parse_django_models(root))
    prisma_files = list(root.glob("prisma/schema.prisma")) + list(root.glob("schema.prisma"))
    for path in prisma_files:
        result = _merge_tables(result, parse_prisma(path))
    sql_files = list(root.glob("**/*.sql"))
    if sql_files:
        result = _merge_tables(result, parse_sql_files(sql_files))
    migrations_dir = root / "database" / "migrations"
    if migrations_dir.exists():
        result = _merge_tables(result, parse_laravel_migrations(migrations_dir))

    needs_llm = stack.orm in ("sequelize", "typeorm", "mongoose")
    candidate_files = []
    if needs_llm or (not result.tables and stack.orm != "raw-sql"):
        for pattern in SCHEMA_CANDIDATE_PATTERNS:
            for path in _walk_files(root, [pattern], max_size=120_000):
                if SENSITIVE_NAME_RE.search(path.relative_to(root).as_posix()):
                    continue
                candidate_files.append(path)
    if candidate_files:
        texts = {
            path.relative_to(root).as_posix(): path.read_text(encoding="utf-8", errors="ignore")
            for path in candidate_files[:20]
        }
        result = _merge_tables(result, extract_with_llm(texts, llm))
    return result
