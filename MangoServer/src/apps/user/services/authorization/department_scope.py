from django.db import router, transaction

from src.apps.user.models import DepartmentProjectProductPermission


class DepartmentProductScopeService:
    @staticmethod
    def replace(*, department_id: int, project_product_ids: list[int], update_user_id: int | None = None) -> None:
        model = DepartmentProjectProductPermission
        using = router.db_for_write(model)
        permissions = model.objects.using(using)
        with transaction.atomic(using=using):
            permissions.filter(department_id=department_id).delete()
            permissions.bulk_create([
                model(
                    department_id=department_id,
                    project_product_id=project_product_id,
                    update_user_id=update_user_id,
                )
                for project_product_id in project_product_ids
            ])
