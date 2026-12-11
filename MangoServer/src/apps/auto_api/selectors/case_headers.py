from mangotools.enums import StatusEnum

from src.apps.auto_api.models import ApiHeaders


def resolve_case_headers(project_product_id: int, header_ids: list[int]) -> tuple[dict[str, str], list[int]]:
    headers = ApiHeaders.objects.filter(project_product_id=project_product_id)
    if not header_ids:
        defaults = headers.filter(status=StatusEnum.SUCCESS.value)
        return {header.key: header.value for header in defaults}, []

    by_id = {header.id: header for header in headers.filter(id__in=header_ids)}
    return (
        {by_id[pk].key: by_id[pk].value for pk in header_ids if pk in by_id},
        [pk for pk in header_ids if pk not in by_id],
    )
