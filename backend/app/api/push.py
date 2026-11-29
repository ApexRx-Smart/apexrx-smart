"""Push notification registration for the patient app.

  PUT  /push-devices          {token, platform, locale}: send this account's
                              reservation updates to this phone (patients)
  POST /push-devices/remove   {token}: stop (on sign-out; the caller's own row)

What is pushed and when: app/services/push/delivery.py. A phone keeps
receiving updates after the session times out (the patient is still waiting
for the pharmacy's answer); it stops when the patient signs out on it.
"""

from fastapi import APIRouter, Response, status

from app.api.deps import DbSession, PatientUser, SignedInUser
from app.schemas.push import PushDeviceRegister, PushDeviceRemove
from app.services.push import delivery

router = APIRouter()


@router.put("", status_code=status.HTTP_204_NO_CONTENT, response_class=Response)
def register_push_device(payload: PushDeviceRegister, user: PatientUser, db: DbSession):
    delivery.register_device(db, user, token=payload.token, platform=payload.platform, locale=payload.locale)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.post("/remove", status_code=status.HTTP_204_NO_CONTENT, response_class=Response)
def remove_push_device(payload: PushDeviceRemove, user: SignedInUser, db: DbSession):
    """Always 204: whether the token was registered is not revealed."""
    delivery.unregister_device(db, user, payload.token)
    return Response(status_code=status.HTTP_204_NO_CONTENT)
