from typing import List

from django.db.models import Q
from django.db.models.functions import Lower

from dexterapp.models import Connection, Relationship, User
from dexterapp.service.exceptions import (
    DoesNotValidate,
    GenericError
)


def get_relationships_for_user(user: User) -> List[Relationship]:
    return Relationship.objects.filter(user=user).order_by(Lower("name"))


def create_relationship(user: User, name: str) -> Relationship:
    if not name:
        raise DoesNotValidate("Tag name must not be bank")

    relationship = user.relationship_set.create(name=name)
    if not relationship:
        raise GenericError(f"Could not create relationship {name}")

    return relationship


def update_relationship(user: User, relationship_id: str, name: str) -> Relationship:
    if not name:
        raise DoesNotValidate("Relationship name must not be blank")
    elif not relationship_id:
        raise DoesNotValidate("Relationship ID must not be blank")

    try:
        relationship = Relationship.objects.get(id=relationship_id,
                                                user=user)
        relationship.name = name
        relationship.save()
    except Relationship.DoesNotExist:
        raise DoesNotValidate(f"Relationship {relationship_id} does not exist")

    return relationship


def delete_relationship(user: User, relationship_id: str):
    try:
        relationship = Relationship.objects.get(id=relationship_id,
                                                user=user)
    except Relationship.DoesNotExist:
        # TODO: Log
        return

    # A connection can't exist without its relationships, so don't delete one that's in use
    if Connection.objects.filter(Q(from_relationship=relationship) | Q(to_relationship=relationship)).exists():
        raise DoesNotValidate("it is still used by at least one connection")

    relationship.delete()
