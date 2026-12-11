import {
  buildScheduledTaskCaseItems,
  buildPublishedBatchItems,
  getApiCasePublicationMeta,
  toApiCaseBatchRunItems,
} from '../../../../src/views/apitest/case/utils/api-case-version'
import type { ApiCaseVersionListRow } from '../../../../src/types/apitest/case-version'

function assertEqual(actual: unknown, expected: unknown, message: string) {
  const actualJson = JSON.stringify(actual)
  const expectedJson = JSON.stringify(expected)
  if (actualJson !== expectedJson) {
    throw new Error(`${message}: expected ${expectedJson}, received ${actualJson}`)
  }
}

assertEqual(
  getApiCasePublicationMeta('unpublished', null),
  { label: '编辑态', color: 'blue' },
  'unpublished case should have an explicit label'
)
assertEqual(
  getApiCasePublicationMeta('published', 'V1'),
  { label: '已发布 V1', color: 'green' },
  'published case should show its release label'
)
assertEqual(
  getApiCasePublicationMeta('prepublished', 'V1', 7),
  { label: '预发布 #7', color: 'orange' },
  'prepublished case should show the candidate ID'
)

const rows: ApiCaseVersionListRow[] = [
  {
    id: 100,
    name: '已发布且有草稿',
    publication_status: 'published',
    published_release_id: 58,
    published_version_label: 'V1',
    draft_version_id: 313,
    prepublished_release_id: null,
    has_unpublished_changes: true,
  },
  {
    id: 101,
    name: '未发布',
    publication_status: 'unpublished',
    published_release_id: null,
    published_version_label: null,
    draft_version_id: 314,
    prepublished_release_id: null,
    has_unpublished_changes: false,
  },
]

assertEqual(
  buildPublishedBatchItems(rows),
  {
    executable: [
      {
        case_id: 100,
        case_release_id: 58,
        version_label: 'V1',
      },
    ],
    blocked: [{ case_id: 101, case_name: '未发布', reason: '请先发布用例' }],
  },
  'batch execution must pin V1 and block an unpublished case'
)

assertEqual(
  buildScheduledTaskCaseItems(
    [
      {
        key: 100,
        title: '创建订单',
        published_release_id: 58,
        release_options: [
          { release_id: 58, version_no: 1, version_label: 'V1', status: 'published' },
        ],
      },
      {
        key: 101,
        title: '删除订单',
        published_release_id: null,
        release_options: [],
      },
    ],
    { '100': 58 }
  ),
  {
    items: [{ case_id: 100, case_release_id: 58 }],
    blocked: [{ case_id: 101, case_name: '删除订单', reason: '请先发布用例' }],
  },
  'scheduled task binding must save the exact selected release'
)

assertEqual(
  buildScheduledTaskCaseItems(
    [
      {
        key: 102,
        title: '已废弃旧版本',
        published_release_id: 60,
        release_options: [
          { release_id: 60, version_no: 1, version_label: 'V1', status: 'deprecated' },
        ],
      },
    ],
    { '102': 60 }
  ),
  {
    items: [{ case_id: 102, case_release_id: 60 }],
    blocked: [],
  },
  'a scheduled task can explicitly pin a historical formal release'
)

assertEqual(
  toApiCaseBatchRunItems(buildPublishedBatchItems(rows).executable),
  [{ case_id: 100, case_release_id: 58 }],
  'batch request must submit the exact published release binding'
)
