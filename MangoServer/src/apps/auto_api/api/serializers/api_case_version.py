from rest_framework import serializers


class ApiCaseVersionQuery(serializers.Serializer):
    case_id = serializers.IntegerField(min_value=1)
    page = serializers.IntegerField(min_value=1, default=1)
    pageSize = serializers.IntegerField(min_value=1, max_value=100, default=20)


class ApiCaseVersionCommand(serializers.Serializer):
    case_id = serializers.IntegerField(min_value=1)
    release_id = serializers.IntegerField(min_value=1, required=False)
    expected_update_time = serializers.DateTimeField(required=True)


class ApiCaseVersionDetailQuery(serializers.Serializer):
    id = serializers.IntegerField(min_value=1)


class ApiCaseApprovalItem(ApiCaseVersionCommand):
    release_id = serializers.IntegerField(min_value=1)


class ApiCaseBatchApprovalCommand(serializers.Serializer):
    cases = ApiCaseApprovalItem(many=True, allow_empty=False, max_length=200)


class ApiCaseBatchReviewQuery(serializers.Serializer):
    case_ids = serializers.ListField(child=serializers.IntegerField(min_value=1), allow_empty=False, max_length=200)


class ApiCaseTestPointCommand(ApiCaseVersionCommand):
    release_id = serializers.IntegerField(min_value=1)
    parameter_id = serializers.IntegerField(min_value=1)
    enabled = serializers.BooleanField(required=True)
