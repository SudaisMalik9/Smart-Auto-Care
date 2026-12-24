from django.db.models import Q

from accounts.models import User
from workshops.models import WorkshopBranch


def managed_branches_for_user(user):
    """
    Return the active WorkshopBranch queryset that `user` is permitted to manage:
      - ADMIN: all active branches belonging to active workshops
      - WORKSHOP_OWNER: all active branches of their active workshops
      - BRANCH_MANAGER: active branches where they are assigned as branch.manager
        or hold an active BRANCH_ADMIN BranchStaff membership
      - Other roles: empty queryset
    """
    if not user or not user.is_authenticated:
        return WorkshopBranch.objects.none()

    base = WorkshopBranch.objects.filter(
        is_active=True,
        workshop__is_active=True,
    )

    if user.role == User.Role.ADMIN:
        return base

    if user.role == User.Role.WORKSHOP_OWNER:
        return base.filter(workshop__owner=user)

    if user.role == User.Role.BRANCH_MANAGER:
        from staff.models import BranchStaff

        return base.filter(
            Q(manager=user)
            | Q(
                staff_members__user=user,
                staff_members__is_active=True,
                staff_members__position=BranchStaff.Position.BRANCH_ADMIN,
            )
        ).distinct()

    return WorkshopBranch.objects.none()


def can_manage_branch(user, branch):
    """
    True if `user` can perform branch-level management operations on `branch`.
    Preserves existing support for ADMIN, WORKSHOP_OWNER, BRANCH_MANAGER,
    and active non-mechanic BranchStaff members assigned to `branch`.
    """
    if not user or not user.is_authenticated or branch is None:
        return False

    if user.role == User.Role.ADMIN:
        return True

    if not branch.is_active or not branch.workshop.is_active:
        return False

    if user.role == User.Role.WORKSHOP_OWNER:
        return branch.workshop.owner_id == user.id

    if user.role == User.Role.BRANCH_MANAGER and branch.manager_id == user.id:
        return True

    from staff.models import BranchStaff

    return (
        BranchStaff.objects.filter(
            user=user,
            branch=branch,
            is_active=True,
        )
        .exclude(position=BranchStaff.Position.MECHANIC)
        .exists()
    )
