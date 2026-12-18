# -*- coding: utf-8 -*-


def post_init_hook(env):
    """Split the name of the existing individuals into first and last name."""
    env["res.partner"]._oski_split_existing()
