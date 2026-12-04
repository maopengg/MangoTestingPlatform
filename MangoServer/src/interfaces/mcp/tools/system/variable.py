from __future__ import annotations

import re

from src.common.exceptions import MangoServerError
from src.common.testing import ObtainTestData, get_data_method_info
from src.interfaces.mcp.common import fail, ok, paginate_list


def _normalize_expression(expression: str) -> str:
    value = (expression or "").strip()
    if value.startswith("${{") and value.endswith("}}"):
        return value[3:-2].strip()
    if value.startswith("${") and value.endswith("}"):
        return value[2:-1].strip()
    return value


def _method_groups() -> list[dict]:
    return get_data_method_info()


def _is_test_data_group(type_group: dict) -> bool:
    return type_group.get("value") == "data"


def _example_parameter_value(key: str) -> str:
    examples = {
        "length": "8",
        "left": "1",
        "right": "100",
        "digits": "3",
        "count": "3",
        "days": "0",
        "day": "0",
        "hours": "0",
        "hour": "0",
        "minutes": "0",
        "minute": "0",
        "seconds": "0",
        "second": "0",
        "extension": "txt",
        "file_name": "文件名称",
        "time_parts": "12:30:00",
        "demo1": "demo1",
        "demo2": "demo2",
    }
    return examples.get(key, key)


def _build_example(method: dict) -> str:
    name = method.get("value") or ""
    parameters = method.get("parameter") or []
    if isinstance(parameters, dict):
        values = [
            value if value is not None else _example_parameter_value(key)
            for key, value in parameters.items()
        ]
    else:
        values = [
            str(item.get("v") if item.get("v") is not None else _example_parameter_value(item.get("f") or ""))
            for item in parameters
        ]
    return "${{" + f"{name}({', '.join(values)})" + "}}"


def _build_expression_template(method: dict) -> str:
    name = method.get("value") or ""
    parameters = method.get("parameter") or []
    if isinstance(parameters, dict):
        args = [str(key) for key in parameters.keys()]
    else:
        args = [str(item.get("f") or "") for item in parameters if item.get("f")]
    return "${{" + f"{name}({', '.join(args)})" + "}}"


def register_system_variable_tools(mcp):
    @mcp.tool()
    def list_test_data_methods(
            keyword: str | None = None,
            include_hidden: bool = False,
            page: int = 1,
            page_size: int = 10,
    ) -> dict:
        """查询平台变量/随机测试数据方法，等同于 GET /system/variable/random/list。

        只返回测试数据分类下的方法，结构按 type_group -> class_group -> method 分组；
        type_label/class_label 可作为测试数据类型展示，method 是可调用的具体方法。
        expression_template 是参数名表达式模板，example 是示例值表达式。

        需要随机测试数据时调用本工具查询方法和参数，再调用 evaluate_test_data_expression 试算，不猜方法名，也不只为生成随机值使用 SQL 或自定义函数。
        同一次执行需要多处复用时，在 Case front_custom 保存表达式并生成一次，请求、断言和清理引用同一缓存变量。

        数据工厂字符串类字段优先使用这些方法生成：
        generator_type=13，generator_config={"value": "${{方法名(...)}}"}。
        """
        hidden_custom_methods = {
            "set_data_factory_cache",
            "get_data_factory_all()",
            "get_data_factory_all",
            "to_frontend_safe_value",
        }
        keyword_value = (keyword or "").strip().lower()
        methods = []
        for type_group in _method_groups():
            if not _is_test_data_group(type_group):
                continue
            for class_group in type_group.get("children") or []:
                for method in class_group.get("children") or []:
                    if not include_hidden and method.get("value") in hidden_custom_methods:
                        continue
                    search_text = " ".join(
                        str(part or "")
                        for part in [
                            type_group.get("label"),
                            type_group.get("value"),
                            class_group.get("label"),
                            class_group.get("value"),
                            method.get("label"),
                            method.get("value"),
                            method.get("parameter"),
                        ]
                    ).lower()
                    if keyword_value and keyword_value not in search_text:
                        continue
                    method_data = dict(method)
                    method_data["type"] = type_group.get("value")
                    method_data["type_label"] = type_group.get("label")
                    method_data["class_name"] = class_group.get("value")
                    method_data["class_label"] = class_group.get("label")
                    method_data["expression_template"] = _build_expression_template(method_data)
                    method_data["example"] = _build_example(method_data)
                    methods.append(method_data)
        paged_methods, count, page, page_size = paginate_list(methods, page, page_size)
        groups_map: dict[str, dict] = {}
        for method in paged_methods:
            type_key = method.get("type") or ""
            class_key = method.get("class_name") or ""
            group = groups_map.setdefault(
                type_key,
                {
                    "label": method.get("type_label"),
                    "value": type_key,
                    "children": {},
                    "count": 0,
                },
            )
            class_group = group["children"].setdefault(
                class_key,
                {
                    "label": method.get("class_label"),
                    "value": class_key,
                    "children": [],
                    "count": 0,
                },
            )
            class_group["children"].append(method)
            class_group["count"] += 1
            group["count"] += 1
        groups = []
        for group in groups_map.values():
            group["children"] = list(group["children"].values())
            groups.append(group)
        return ok({"items": groups, "count": count, "page": page, "page_size": page_size})

    @mcp.tool()
    def evaluate_test_data_expression(expression: str) -> dict:
        """试算 list_test_data_methods 查到的真实方法表达式，等同于 GET /system/variable/value?name=${{...}}。

        仅验证表达式能力，不写入 Case 执行缓存。返回值是本次预览值，不应固化为业务前置；保存表达式到 Case front_custom，运行时生成一次，后续统一引用缓存变量。
        """
        normalized = _normalize_expression(expression)
        if not normalized:
            return fail("请输入需要测试的方法", "TEST_DATA_EXPRESSION_EMPTY")
        if not re.search(r"\((.*?)\)", normalized):
            return fail("变量表达式必须包含方法调用，例如 ${{str_random_string(8)}}", "INVALID_TEST_DATA_EXPRESSION")
        try:
            value = ObtainTestData().regular(normalized)
        except MangoServerError as error:
            return fail(error.msg, str(error.code))
        return ok(
            {
                "expression": "${{" + normalized + "}}",
                "normalized_expression": normalized,
                "value": str(value),
            },
            "变量表达式执行成功",
        )
