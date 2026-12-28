from typing import List

from django.db import transaction
from django.db.models import Q

from dexterapp.models import Connection, Person, Relationship, User
from dexterapp.service.exceptions import (
    AlreadyConnected,
    DoesNotValidate,
    GenericError
)


def get_all_connections_for_person(user: User,
                                   person_id: str) -> List:
    from_connections = get_connections_from_person(user=user,
                                                   from_person_id=person_id)
    to_connections = get_connections_to_person(user=user,
                                               to_person_id=person_id)
    result = [(c.id, c.to_person, c.to_relationship) for c in from_connections]
    result.extend((c.id, c.from_person, c.from_relationship) for c in to_connections)

    return result


def get_connections_from_person(user: User,
                                from_person_id: str) -> List[Connection]:
    connections = Connection.objects.filter(user=user,
                                            from_person_id=from_person_id)
    return connections


def get_connections_to_person(user: User,
                              to_person_id: str) -> List[Connection]:
    connections = Connection.objects.filter(user=user,
                                            to_person_id=to_person_id)
    return connections


def get_connections_between(user: User,
                            person: Person,
                            other_person: Person) -> List[Connection]:
    """Connections between two people, whichever of their pages they were added from."""
    return Connection.objects.filter(Q(from_person=person, to_person=other_person) |
                                     Q(from_person=other_person, to_person=person),
                                     user=user)


def add_connection_to_person(user: User,
                             from_person_id: str,
                             to_person_id: str,
                             from_relationship_id: str,
                             to_relationship_id: str,
                             overwrite: bool = False) -> Connection:
    """
    Two people have at most one connection. If they already have one, this raises
    AlreadyConnected unless overwrite is set, in which case the new one replaces it.
    """
    try:
        from_person = Person.objects.get(id=from_person_id,
                                         user=user)
    except Person.DoesNotExist:
        raise DoesNotValidate(f"Person {from_person_id} does not exist")

    try:
        to_person = Person.objects.get(id=to_person_id,
                                       user=user)
    except Person.DoesNotExist:
        raise DoesNotValidate(f"Person {to_person_id} does not exist")

    if from_person == to_person:
        raise DoesNotValidate("A person can't be connected to themselves")

    try:
        from_relationship = Relationship.objects.get(id=from_relationship_id, user=user)
        to_relationship = Relationship.objects.get(id=to_relationship_id, user=user)
    except Relationship.DoesNotExist as e:
        raise DoesNotValidate(f"Relationship does not exist {e}")

    existing = get_connections_between(user, from_person, to_person)
    if existing and not overwrite:
        raise AlreadyConnected(f"{from_person.full_name} and {to_person.full_name} are already connected")

    with transaction.atomic():
        existing.delete()
        return Connection.objects.create(user=user,
                                         from_person=from_person,
                                         to_person=to_person,
                                         from_relationship=from_relationship,
                                         to_relationship=to_relationship)


def delete_connection(user: User,
                      connection_id: str):
    try:
        connection = Connection.objects.get(user=user,
                                            id=connection_id)
        connection.delete()
    except Connection.DoesNotExist:
        # TODO: Log
        pass
