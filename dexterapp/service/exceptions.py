class GenericError(Exception):
    pass


class DoesNotValidate(Exception):
    pass


class AlreadyConnected(DoesNotValidate):
    """Two people already have a connection, and replacing it wasn't confirmed."""
    pass
