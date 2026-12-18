# -*- coding: utf-8 -*-
MIN_VOLUME_DIGITS = 4


def post_init_hook(env):
    """Small products (100 x 50 x 20 mm = 0.0001 m3) need more than the 2
    decimals of the core "Volume" precision. Raise it, never lower it."""
    precision = env.ref("product.decimal_volume", raise_if_not_found=False)
    if precision and precision.digits < MIN_VOLUME_DIGITS:
        precision.digits = MIN_VOLUME_DIGITS
