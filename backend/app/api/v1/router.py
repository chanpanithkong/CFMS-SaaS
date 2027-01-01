from fastapi import APIRouter

from app.api.v1 import (
    auth,
    auth_pin,
    auth_quick,
    billing_pay_fin,
    catalog,
    company_billing,
    crm_delivery_rpt,
    customer_screen,
    front_office,
    iam_settings,
    offline,
    platform,
    platform_billing,
    platform_operations,
    platform_plans,
    platform_support,
    service_ops,
    subscription,
    supply_chain,
    support,
    workspace,
)

api_router = APIRouter()
api_router.include_router(auth.router)
api_router.include_router(auth_pin.router)
api_router.include_router(auth_quick.router)
api_router.include_router(workspace.router)
# Without a sign-in and at every address, so they come before the console, which only exists at its own
api_router.include_router(platform_plans.public)
api_router.include_router(platform_operations.public)
api_router.include_router(company_billing.public)
api_router.include_router(platform_plans.router)
api_router.include_router(platform_support.router)
api_router.include_router(platform_operations.router)
api_router.include_router(platform_billing.router)
api_router.include_router(platform.router)
api_router.include_router(subscription.router)
api_router.include_router(company_billing.router)
api_router.include_router(support.router)
api_router.include_router(iam_settings.router)
api_router.include_router(catalog.router)
api_router.include_router(service_ops.router)
api_router.include_router(billing_pay_fin.router)
api_router.include_router(supply_chain.router)
api_router.include_router(crm_delivery_rpt.router)
api_router.include_router(front_office.router)
api_router.include_router(offline.router)
api_router.include_router(customer_screen.router)
