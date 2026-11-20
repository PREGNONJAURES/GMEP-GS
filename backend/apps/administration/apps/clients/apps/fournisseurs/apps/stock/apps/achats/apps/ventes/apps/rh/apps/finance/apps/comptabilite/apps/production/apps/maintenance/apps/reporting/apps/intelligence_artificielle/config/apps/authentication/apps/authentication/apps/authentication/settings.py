from datetime import timedelta

SIMPLE_JWT = {

    "ACCESS_TOKEN_LIFETIME":
        timedelta(hours=8),

    "REFRESH_TOKEN_LIFETIME":
        timedelta(days=7),

    "ROTATE_REFRESH_TOKENS":
        True,

    "BLACKLIST_AFTER_ROTATION":
        True,

}

INSTALLED_APPS += [

    "rest_framework_simplejwt",

    "rest_framework_simplejwt.token_blacklist",

]