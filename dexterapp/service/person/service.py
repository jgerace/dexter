import arrow
from typing import List

from django.db import transaction
from django.db.models import Q
from django.db.models.functions import Lower

from dexterapp.models import (
    Connection,
    EmailAddress,
    Person,
    PersonTag,
    PhoneNumber,
    User
)
from dexterapp.service.exceptions import (
    DoesNotValidate,
    GenericError
)


def get_people_for_user(user: User):
    return Person.objects.filter(user=user)


def search_people(user: User, query: str = "", network_id: str = None) -> List[Person]:
    """
    People sorted by name. Every word in the query must appear in the first or last name.
    """
    people = Person.objects.filter(user=user)
    for word in query.split():
        people = people.filter(Q(first_name__icontains=word) | Q(last_name__icontains=word))
    if network_id:
        people = people.filter(network__id=network_id)

    return people.order_by(Lower("first_name"), Lower("last_name")).prefetch_related("network_set", "persontag_set__tag")


def get_recently_added_people(user: User, limit: int = 4) -> List[Person]:
    return Person.objects.filter(user=user).order_by("-created_at").prefetch_related("network_set")[:limit]


def get_person(user: User, person_id: str) -> Person:
    try:
        person = Person.objects.get(user=user,
                                    id=person_id)
    except Person.DoesNotExist:
        raise DoesNotValidate(f"Could not retrieve {person_id}")

    return person


def get_people_with_birthdays_in_range(user: User,
                                       start_date: arrow.Arrow,
                                       end_date: arrow.Arrow) -> List[Person]:
    """
    :param user:
    :param start_date: YYYY-MM-DD format
    :param end_date: YYYY-MM-DD format
    :return:
    """
    # Match each day in the range, so ranges that cross a month or year work
    in_range = Q()
    for day in arrow.Arrow.range("day", start_date, end_date):
        in_range |= Q(birthday__month=day.month, birthday__day=day.day)

    return Person.objects.filter(in_range, user=user)


def create_person(user: User,
                  first_name: str,
                  last_name: str = "",
                  birthday=None,
                  pronouns: str = "",
                  gender: str = "",
                  notes: str = "") -> Person:
    if not first_name:
        raise DoesNotValidate("First name must not be bank")

    person = user.person_set.create(first_name=first_name,
                                    last_name=last_name,
                                    birthday=birthday,
                                    pronouns=pronouns,
                                    gender=gender,
                                    notes=notes,
                                    user=user)
    if not person:
        raise GenericError(f"Could not create person {first_name} {last_name}")

    return person


def update_person(user: User,
                  person_id: str,
                  first_name: str,
                  last_name: str,
                  birthday=None,
                  pronouns: str = "",
                  gender: str = "",
                  notes: str = "") -> Person:
    if not first_name:
        raise DoesNotValidate("First name must not be bank")

    try:
        person = Person.objects.get(id=person_id,
                                    user=user)
    except Person.DoesNotExist:
        raise DoesNotValidate(f"Could not retrieve Person {person_id}")

    person.first_name = first_name
    person.last_name = last_name
    person.birthday = birthday
    person.pronouns = pronouns
    person.gender = gender
    person.notes = notes

    person.save()

    return person


def delete_person(user: User, person_id: str):
    try:
        person = Person.objects.get(id=person_id,
                                    user=user)
        # These don't cascade in the database, so they would block the delete
        with transaction.atomic():
            Connection.objects.filter(Q(from_person=person) | Q(to_person=person)).delete()
            PersonTag.objects.filter(person=person).delete()
            EmailAddress.objects.filter(person=person).delete()
            PhoneNumber.objects.filter(person=person).delete()
            person.delete()
    except Person.DoesNotExist:
        # TODO: Log
        pass
