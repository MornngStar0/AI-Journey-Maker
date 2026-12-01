from enum import Enum


class OrgRole(str, Enum):
    OWNER = "owner"
    ADMIN = "admin"
    BA = "ba"
    SCRUM_MASTER = "scrum_master"
    QA_LEAD = "qa_lead"
    TESTER = "tester"
    REVIEWER = "reviewer"
    VIEWER = "viewer"


ALL_ROLES = {r.value for r in OrgRole}
ADMIN_ROLES = {OrgRole.OWNER.value, OrgRole.ADMIN.value}
PROJECT_WRITE_ROLES = {OrgRole.OWNER.value, OrgRole.ADMIN.value, OrgRole.BA.value, OrgRole.QA_LEAD.value}
CAPTURE_WRITE_ROLES = {
    OrgRole.OWNER.value,
    OrgRole.ADMIN.value,
    OrgRole.BA.value,
    OrgRole.SCRUM_MASTER.value,
    OrgRole.QA_LEAD.value,
}
WORKFLOW_EDIT_ROLES = {
    OrgRole.OWNER.value,
    OrgRole.ADMIN.value,
    OrgRole.BA.value,
    OrgRole.QA_LEAD.value,
    OrgRole.REVIEWER.value,
}
WORKFLOW_APPROVE_ROLES = {OrgRole.OWNER.value, OrgRole.ADMIN.value, OrgRole.QA_LEAD.value}
ISSUE_REPORT_ROLES = {
    OrgRole.OWNER.value,
    OrgRole.ADMIN.value,
    OrgRole.BA.value,
    OrgRole.SCRUM_MASTER.value,
    OrgRole.QA_LEAD.value,
    OrgRole.TESTER.value,
    OrgRole.REVIEWER.value,
}
EXPORT_CREATE_ROLES = ISSUE_REPORT_ROLES
