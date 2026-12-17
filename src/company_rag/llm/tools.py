from langchain_core.tools import BaseTool, tool

from company_rag.core.authorization import AuthorizationError
from company_rag.models.tools import MyLeaveBalanceInput as MyLeaveBalanceInput
from company_rag.models.user import UserContext
from company_rag.services.leave_service import get_leave_balance


def create_leave_balance_tool(user: UserContext) -> BaseTool:
    """Create a fresh tool for this user's context; this does not authenticate them."""
    if not isinstance(user, UserContext):
        raise AuthorizationError("A backend-supplied user context is required.")
    user = UserContext.model_validate(user)

    @tool(args_schema=MyLeaveBalanceInput.model_json_schema())
    def get_my_leave_balance() -> dict[str, str | int]:
        """Read the current user's remaining annual and sick leave days.

        Use for personal remaining balances, not general policy entitlements or
        another employee's records. No arguments are needed.
        """
        balance = get_leave_balance(user, user.employee_id)
        return balance.model_dump()

    return get_my_leave_balance
