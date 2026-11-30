from mangotools.enums import StatusEnum

from src.apps.test_center.selectors.querysets import TestCenterQuerySelector
from src.apps.user.services.authorization.permission import GUEST_ROLE_NAME, PermissionMenuService, ProjectProductScopeService


class PersonalAccessSelector:
    @classmethod
    def read(cls, user):
        super_admin = PermissionMenuService.is_effective_super_admin(user)
        unrestricted = super_admin or ProjectProductScopeService.can_view_all_project_data(user)
        products = TestCenterQuerySelector.project_product().filter(project__status=StatusEnum.SUCCESS.value)
        if not unrestricted:
            products = products.filter(id__in=ProjectProductScopeService.project_product_ids_for_user(user))
        products = list(products.order_by('project_id', 'id').values('id', 'name', 'project_id', 'project__name'))
        projects = {}
        for product in products:
            project = projects.setdefault(product['project_id'], {
                'key': f"project:{product['project_id']}", 'title': product['project__name'], 'children': []})
            project['children'].append({'key': f"product:{product['id']}", 'title': product['name']})
        menu_keys = PermissionMenuService.menu_keys_for_user(user)
        menu_count = 0

        def visible_tree(nodes):
            nonlocal menu_count
            result = []
            for node in nodes:
                if node.get('hidden'):
                    continue
                children = visible_tree(node.get('children') or [])
                key = node.get('permissionKey')
                if key not in menu_keys and not children:
                    continue
                item = {'key': key or node['menuUrl'], 'title': node['menuName']}
                if children:
                    item['children'] = children
                else:
                    menu_count += 1
                result.append(item)
            return result

        menus = visible_tree(PermissionMenuService.menu_tree())
        role = getattr(user, 'role', None)
        return {'is_super_admin': super_admin, 'role_name': role.name if role else GUEST_ROLE_NAME,
                'role_description': role.description or '' if role else '', 'unrestricted_projects': unrestricted,
                'project_tree': list(projects.values()), 'menu_tree': menus,
                'product_count': len(products), 'menu_count': menu_count}
