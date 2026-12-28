import arrow
from django.contrib.auth import get_user_model
from django.db import connection
from django.test import TestCase

from . import service as PersonService
from dexterapp.models import (
    Connection,
    EmailAddress,
    Network,
    Person,
    PersonTag,
    PhoneNumber,
    Relationship,
    Tag
)
from dexterapp.service.exceptions import (
    DoesNotValidate,
    GenericError
)


class TestPersonService(TestCase):
    def setUp(self):
        self.user = get_user_model()(
            username="asdf",
            first_name="First",
            last_name="Last",
            email="test@example.com"
        )
        self.user.save()

        self.person = Person(user=self.user,
                             first_name="Test",
                             last_name="Person",
                             birthday=arrow.utcnow().shift(days=3).date())
        self.person.save()

        self.person2 = Person(user=self.user,
                              first_name="Test2",
                              last_name="Person2",
                              birthday=arrow.utcnow().shift(days=12).date())
        self.person2.save()

    def test_get_people_for_user(self):
        people = PersonService.get_people_for_user(user=self.user)

        self.assertEqual(len(people), 2)

    def test_get_person(self):
        person = PersonService.get_person(user=self.user,
                                          person_id=self.person.id)
        self.assertEqual(person.id, self.person.id)

    def test_get_person_invalid(self):
        with self.assertRaises(DoesNotValidate):
            PersonService.get_person(user=self.user,
                                     person_id=self.user.id)

    def test_get_people_with_birthdays_in_range(self):
        people = PersonService.get_people_with_birthdays_in_range(user=self.user,
                                                                  start_date=arrow.utcnow(),
                                                                  end_date=arrow.utcnow().shift(days=7))
        self.assertEqual(len(people), 1)
        self.assertEqual(people[0].id, self.person.id)

    def test_birthdays_in_range_across_month_end(self):
        def add(name, birthday):
            return PersonService.create_person(user=self.user, first_name=name, last_name="X", birthday=birthday)
        PersonService.get_people_for_user(user=self.user).update(birthday=None)
        add("Past", "1990-12-20")
        add("Before", "1990-12-30")
        add("After", "1990-01-02")
        add("Later", "1990-01-20")
        people = PersonService.get_people_with_birthdays_in_range(user=self.user,
                                                                  start_date=arrow.get("2026-12-28"),
                                                                  end_date=arrow.get("2027-01-04"))
        self.assertEqual({p.first_name for p in people}, {"Before", "After"})

    def test_create_person(self):
        birthday = arrow.utcnow().date()
        person = PersonService.create_person(user=self.user,
                                             first_name="New",
                                             last_name="Person",
                                             birthday=birthday,
                                             pronouns="ASDF",
                                             gender="QWER",
                                             notes="NOTES")
        self.assertEqual(person.user, self.user)
        self.assertEqual(person.first_name, "New")
        self.assertEqual(person.last_name, "Person")
        self.assertEqual(person.birthday, birthday)
        self.assertEqual(person.pronouns, "ASDF")
        self.assertEqual(person.gender, "QWER")
        self.assertEqual(person.notes, "NOTES")

    def test_create_person_invalid_first_name(self):
        birthday = arrow.utcnow().date()
        with self.assertRaises(DoesNotValidate):
            PersonService.create_person(user=self.user,
                                        first_name="",
                                        last_name="Person",
                                        birthday=birthday,
                                        pronouns="ASDF",
                                        gender="QWER",
                                        notes="NOTES")

    def test_create_person_without_last_name(self):
        person = PersonService.create_person(user=self.user,
                                             first_name="New",
                                             last_name="")
        self.assertEqual(person.full_name, "New")

    def test_full_name_when_last_name_cleared(self):
        self.person.last_name = None
        self.assertEqual(self.person.full_name, "Test")

    def test_update_person(self):
        birthday = arrow.utcnow().date()
        PersonService.update_person(user=self.user,
                                    person_id=self.person.id,
                                    first_name="NewFirst",
                                    last_name="NewLast",
                                    birthday=birthday,
                                    pronouns="New",
                                    gender="New",
                                    notes="New")

        self.person.refresh_from_db()
        self.assertEqual(self.person.first_name, "NewFirst")
        self.assertEqual(self.person.last_name, "NewLast")
        self.assertEqual(self.person.birthday, birthday)
        self.assertEqual(self.person.pronouns, "New")
        self.assertEqual(self.person.gender, "New")
        self.assertEqual(self.person.notes, "New")

    def test_update_person_invalid_first_name(self):
        birthday = arrow.utcnow().date()

        with self.assertRaises(DoesNotValidate):
            PersonService.update_person(user=self.user,
                                        person_id=self.person.id,
                                        first_name="",
                                        last_name="NewLast",
                                        birthday=birthday,
                                        pronouns="New",
                                        gender="New",
                                        notes="New")

    def test_update_person_invalid_person(self):
        birthday = arrow.utcnow().date()

        with self.assertRaises(DoesNotValidate):
            PersonService.update_person(user=self.user,
                                        person_id=self.user.id,
                                        first_name="NewFirst",
                                        last_name="NewLast",
                                        birthday=birthday,
                                        pronouns="New",
                                        gender="New",
                                        notes="New")

    def test_delete_person(self):
        PersonService.delete_person(user=self.user,
                                    person_id=self.person.id)

        with self.assertRaises(Person.DoesNotExist):
            self.person.refresh_from_db()

    def test_delete_person_with_related_records(self):
        friend = Relationship.objects.create(user=self.user, name="friend")
        for a, b in [(self.person, self.person2), (self.person2, self.person)]:
            Connection.objects.create(user=self.user, from_person=a, to_person=b,
                                      from_relationship=friend, to_relationship=friend)
        tag = Tag.objects.create(user=self.user, name="tag")
        for person in [self.person, self.person2]:
            PersonTag.objects.create(user=self.user, person=person, tag=tag)
            EmailAddress.objects.create(user=self.user, person=person, label="Home", email="a@example.com")
            PhoneNumber.objects.create(user=self.user, person=person, label="Home", number="555-0100")

        PersonService.delete_person(user=self.user,
                                    person_id=self.person.id)

        connection.check_constraints()
        self.assertFalse(Person.objects.filter(id=self.person.id).exists())
        self.assertEqual(Connection.objects.count(), 0)
        # The other person's records are untouched
        for model in [PersonTag, EmailAddress, PhoneNumber]:
            self.assertEqual([r.person for r in model.objects.all()], [self.person2])

    def test_search_people(self):
        def names(**kwargs):
            return [p.first_name for p in PersonService.search_people(user=self.user, **kwargs)]
        network = Network.objects.create(user=self.user, name="Club")
        network.people.add(self.person2)

        self.assertEqual(names(), ["Test", "Test2"])
        self.assertEqual(names(query="PERSON2"), ["Test2"])
        self.assertEqual(names(query="test2 per"), ["Test2"])
        self.assertEqual(names(query="nobody"), [])
        self.assertEqual(names(network_id=network.id), ["Test2"])

    def test_get_recently_added_people(self):
        people = PersonService.get_recently_added_people(user=self.user, limit=1)
        self.assertEqual([p.id for p in people], [self.person2.id])
