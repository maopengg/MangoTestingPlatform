from rest_framework.decorators import action
from rest_framework.viewsets import ViewSet

from src.apps.system.services.websocket.web_feedback import WebFeedbackService
from src.apps.task_center.selectors.web_feedback import WebFeedbackTaskSelector
from src.common.decorators.error_response import error_response
from src.common.responses.response_data import ResponseData
from src.common.responses.response_msg import RESPONSE_MSG_0001


class WebFeedbackViews(ViewSet):
    @action(methods=['get'], detail=False)
    @error_response('system')
    def active(self, request):
        """获取本人活动执行器任务的轻量反馈快照。"""
        user = request.user.user_obj
        rows = WebFeedbackTaskSelector.active(user.id)
        items = [WebFeedbackService.active_task(row, user.id).model_dump(mode='json') for row in rows[:100]]
        return ResponseData.success(RESPONSE_MSG_0001, {'items': items, 'has_more': len(rows) > 100},
                                    headers={'Cache-Control': 'no-store'})
