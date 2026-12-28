from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse

from . import service as ConnectionService
from dexterapp.models import (
    Connection,
    Person,
    Relationship
)
from dexterapp.service.exceptions import (
    AlreadyConnected,
    DoesNotValidate,
    GenericError
)


class TestConnectionService(TestCase):
    def setUp(self):
        self.user = get_user_model()(
            first_name="First",
            last_name="Last",
            email="test@example.com"
        )
        self.user.save()

        self.person1 = Person(user=self.user,
                             first_name="From",
                             last_name="Person")
        self.person1.save()

        self.person2 = Person(user=self.user,
                                  first_name="To",
                                  last_name="Person")
        self.person2.save()

        self.relationship1 = Relationship(user=self.user,
                                          name="relationship 1")
        self.relationship1.save()

        self.relationship2 = Relationship(user=self.user,
                                          name="relationship 2")
        self.relationship2.save()

        self.connection_1_to_2 = Connection(user=self.user,
                                            from_person=self.person1,
                                            from_relationship=self.relationship1,
                                            to_person=self.person2,
                                            to_relationship=self.relationship2)
        self.connection_1_to_2.save()

        self.connection_2_to_1 = Connection(user=self.user,
                                            from_person=self.person2,
                                            from_relationship=self.relationship2,
                                            to_person=self.person1,
                                            to_relationship=self.relationship1)
        self.connection_2_to_1.save()

    def test_get_all_connections_for_person(self):
        connections = ConnectionService.get_all_connections_for_person(user=self.user,
                                                                       person_id=self.person1.id)
        self.assertEqual(len(connections), 2)

        connection1 = connections[0]
        self.assertEqual(connection1[0], self.connection_1_to_2.id)
        self.assertEqual(connection1[1], self.person2)
        self.assertEqual(connection1[2], self.relationship2)

        connection2 = connections[1]
        self.assertEqual(connection2[0], self.connection_2_to_1.id)
        self.assertEqual(connection2[1], self.person2)
        self.assertEqual(connection2[2], self.relationship2)

    def test_get_connections_from_person(self):
        connections = ConnectionService.get_connections_from_person(user=self.user,
                                                                    from_person_id=self.person1.id)

        self.assertEqual(len(connections), 1)
        connection = connections[0]
        self.assertEqual(connection.id, self.connection_1_to_2.id)
        self.assertEqual(connection.from_person, self.person1)
        self.assertEqual(connection.to_person, self.person2)
        self.assertEqual(connection.from_relationship, self.relationship1)
        self.assertEqual(connection.to_relationship, self.relationship2)

    def test_get_connections_to_person(self):
        connections = ConnectionService.get_connections_to_person(user=self.user,
                                                                  to_person_id=self.person1.id)

        self.assertEqual(len(connections), 1)
        connection = connections[0]
        self.assertEqual(connection.id, self.connection_2_to_1.id)
        self.assertEqual(connection.from_person, self.person2)
        self.assertEqual(connection.to_person, self.person1)
        self.assertEqual(connection.from_relationship, self.relationship2)
        self.assertEqual(connection.to_relationship, self.relationship1)

    def add_connection(self, from_person, to_person, **kwargs):
        return ConnectionService.add_connection_to_person(user=self.user,
                                                          from_person_id=from_person.id,
                                                          to_person_id=to_person.id,
                                                          from_relationship_id=self.relationship1.id,
                                                          to_relationship_id=self.relationship2.id,
                                                          **kwargs)

    def test_add_connection_already_connected(self):
        Connection.objects.all().delete()
        self.add_connection(self.person1, self.person2)

        # Blocked from either person's page
        for people in [(self.person1, self.person2), (self.person2, self.person1)]:
            with self.assertRaises(AlreadyConnected):
                self.add_connection(*people)
        self.assertEqual(Connection.objects.count(), 1)

        # Other people are unaffected, and deleting makes room for a new connection
        person3 = Person.objects.create(user=self.user, first_name="Third")
        self.add_connection(person3, self.person1)
        Connection.objects.filter(to_person=self.person2).delete()
        self.add_connection(self.person2, self.person1)
        self.assertEqual(Connection.objects.count(), 2)

    def test_add_connection_to_self(self):
        with self.assertRaises(DoesNotValidate):
            self.add_connection(self.person1, self.person1)

    def test_add_connection_overwrite(self):
        # From the other person's page, so the replacement points the other way
        connection = self.add_connection(self.person2, self.person1, overwrite=True)

        self.assertEqual(list(Connection.objects.all()), [connection])
        self.assertEqual(connection.from_person, self.person2)

    def test_overwrite_keeps_existing_if_invalid(self):
        with self.assertRaises(DoesNotValidate):
            ConnectionService.add_connection_to_person(user=self.user,
                                                       from_person_id=self.person1.id,
                                                       to_person_id=self.person2.id,
                                                       from_relationship_id=self.user.id,
                                                       to_relationship_id=self.relationship2.id,
                                                       overwrite=True)
        self.assertEqual(Connection.objects.count(), 2)

    def test_prompt_before_overwriting(self):
        self.connection_2_to_1.delete()
        self.client.force_login(self.user)
        url = reverse("add_connection_to_person", args=[self.person2.id])
        # Currently person2 has relationship 2 and person1 has relationship 1. Swap them.
        data = {"to_person_id": self.person1.id,
                "from_relationship_id": self.relationship1.id,
                "to_relationship_id": self.relationship2.id}

        response = self.client.post(url, data, follow=True)
        self.assertContains(response, "Replace connection?")
        replace = response.context["connection_to_replace"]
        self.assertEqual(replace["current_from_relationship"], self.relationship2)
        self.assertEqual(replace["current_to_relationship"], self.relationship1)
        self.assertEqual(list(Connection.objects.all()), [self.connection_1_to_2])

        response = self.client.post(url, {**data, "overwrite": "yes"}, follow=True)
        self.assertNotContains(response, "Replace connection?")
        connection = Connection.objects.get()
        self.assertEqual((connection.from_person, connection.from_relationship), (self.person2, self.relationship1))

    def test_add_connection_to_person(self):
        Connection.objects.all().delete()
        connection = ConnectionService.add_connection_to_person(user=self.user,
                                                                from_person_id=self.person1.id,
                                                                to_person_id=self.person2.id,
                                                                from_relationship_id=self.relationship1.id,
                                                                to_relationship_id=self.relationship2.id)

        self.assertEqual(connection.from_person, self.person1)
        self.assertEqual(connection.to_person, self.person2)
        self.assertEqual(connection.from_relationship, self.relationship1)
        self.assertEqual(connection.to_relationship, self.relationship2)

    def test_delete_connection(self):
        connection = Connection.objects.get(id=self.connection_1_to_2.id)
        self.assertEqual(connection.id, self.connection_1_to_2.id)

        ConnectionService.delete_connection(user=self.user,
                                            connection_id=self.connection_1_to_2.id)

        with self.assertRaises(Connection.DoesNotExist):
            Connection.objects.get(id=self.connection_1_to_2.id)
