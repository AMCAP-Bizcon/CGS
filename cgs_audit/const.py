AUDIT_STATUS_SIGNIFICANCE = {
    'In Progress': 1,
    'Research': 2,
    'Ready': 3,
    'Complete': 4,
    'Cancelled': 5
}
AUDIT_WORKFLOW_STATUS_SELECTION = [
    ('10_ready', 'Ready'),
    ('20_in_progress', 'In Progress'),
    ('30_research', 'Research'),
    ('40_complete', 'Complete'),
    ('50_cancelled', 'Cancelled')
]
ACTIVE_AR_DUE_SOON = ('active_ar_due_soon', 'Active - AR Due Soon')
ACTIVE_CURRENT_ON_ARS = ('active_current_on_ars', 'Active - Current on ARs')
ACTIVE_NO_AR_REQUIRED = ('active_no_ar_required', 'Active - No ARs Required')
ACTIVE_SEE_NOTES = ('active_see_notes', 'Active but See Notes')
INACTIVE_INVOLUNTARY = ('inactive_involuntary', 'Inactive Involuntary')
INACTIVE_VOLUNTARY = ('inactive_voluntary', 'Inactive Voluntary')
NOT_FOUND = ('not_found', 'Not Found')
DUPLICATE = ('duplicate', 'Duplicate')
RESEARCHING = ('researching', 'Researching')

AUDIT_STATUS_SELECTION = [
    ACTIVE_AR_DUE_SOON,
    ACTIVE_CURRENT_ON_ARS,
    ACTIVE_NO_AR_REQUIRED,
    ACTIVE_SEE_NOTES,
    INACTIVE_INVOLUNTARY,
    INACTIVE_VOLUNTARY,
    NOT_FOUND,
    DUPLICATE,
    RESEARCHING,
]

ACTIVE_AUDIT_STATUSES = [
    ACTIVE_AR_DUE_SOON[0],
    ACTIVE_CURRENT_ON_ARS[0],
    ACTIVE_NO_AR_REQUIRED[0],
    ACTIVE_SEE_NOTES[0],
]

VALID_AUDIT_STATUSES = ACTIVE_AUDIT_STATUSES + [
    INACTIVE_INVOLUNTARY[0],
    INACTIVE_VOLUNTARY[0],
]

CONFIRM_SERVICE_STATUSES = [
    DUPLICATE[0],
    NOT_FOUND[0],
    RESEARCHING[0]
]

