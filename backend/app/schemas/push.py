from typing import Literal

from pydantic import BaseModel, Field

# Expo push tokens: ExponentPushToken[...] (or the newer ExpoPushToken[...]).
# The same pattern is enforced by the push_device_token_check constraint.
EXPO_TOKEN_PATTERN = r"^Expo(nent)?PushToken\[[A-Za-z0-9_-]{10,200}\]$"


class PushDeviceRemove(BaseModel):
    token: str = Field(max_length=255, pattern=EXPO_TOKEN_PATTERN)


class PushDeviceRegister(PushDeviceRemove):
    platform: Literal["ios", "android"]
    # The language of the texts on this phone (the app's language setting).
    locale: Literal["en", "fr", "rw"] = "en"
