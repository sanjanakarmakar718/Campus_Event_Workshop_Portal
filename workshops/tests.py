import io
from datetime import timedelta

from django.contrib.auth.models import User
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase
from django.urls import reverse
from django.utils import timezone
from PIL import Image

from .models import Profile, Workshop, WorkshopProposal


def make_test_image(name='avatar.png', fmt='PNG', size=(50, 50)):
    buffer = io.BytesIO()
    img = Image.new('RGB', size, color='blue')
    img.save(buffer, format=fmt)
    buffer.seek(0)
    return SimpleUploadedFile(name, buffer.read(), content_type=f'image/{fmt.lower()}')


class WorkshopPortalTests(TestCase):
    def setUp(self):
        self.user1 = User.objects.create_user(
            username='alice', email='alice@example.com', password='Password123!'
        )
        self.user2 = User.objects.create_user(
            username='bob', email='bob@example.com', password='Password123!'
        )
        self.future_date = timezone.localdate() + timedelta(days=5)
        self.past_date = timezone.localdate() - timedelta(days=5)

    def test_home_and_badges(self):
        Workshop.objects.create(
            title='Upcoming AI',
            speaker_name='Dr. Smith',
            session_date=self.future_date,
            duration_hours=2,
            venue='Hall A',
            seat_limit=50,
            description='Intro to AI',
            created_by=self.user1,
        )
        Workshop.objects.create(
            title='Past Web',
            speaker_name='Jane Doe',
            session_date=self.past_date,
            duration_hours=2,
            venue='Hall B',
            seat_limit=30,
            description='Web basics',
            created_by=self.user1,
        )
        resp = self.client.get(reverse('home'))
        self.assertEqual(resp.status_code, 200)
        self.assertContains(resp, 'Upcoming')
        self.assertContains(resp, 'Completed')

    def test_workshop_crud_and_ownership(self):
        # Anonymous user redirected to login
        resp = self.client.get(reverse('workshop_create'))
        self.assertEqual(resp.status_code, 302)

        # Create
        self.client.login(username='alice', password='Password123!')
        resp = self.client.post(
            reverse('workshop_create'),
            {
                'title': 'Django Basics',
                'speaker_name': 'Alice',
                'session_date': self.future_date.isoformat(),
                'duration_hours': 3,
                'venue': 'Room 101',
                'seat_limit': 40,
                'description': 'Learn Django.',
            },
        )
        self.assertEqual(resp.status_code, 302)
        workshop = Workshop.objects.get(title='Django Basics')

        # Detail
        resp = self.client.get(reverse('workshop_detail', args=[workshop.pk]))
        self.assertEqual(resp.status_code, 200)
        self.assertContains(resp, 'Django Basics')

        # Non-owner cannot edit or delete
        self.client.login(username='bob', password='Password123!')
        resp = self.client.get(reverse('workshop_update', args=[workshop.pk]))
        self.assertEqual(resp.status_code, 403)
        resp = self.client.post(reverse('workshop_delete', args=[workshop.pk]))
        self.assertEqual(resp.status_code, 403)

        # Owner can edit & delete
        self.client.login(username='alice', password='Password123!')
        resp = self.client.post(
            reverse('workshop_update', args=[workshop.pk]),
            {
                'title': 'Django Advanced',
                'speaker_name': 'Alice',
                'session_date': self.future_date.isoformat(),
                'duration_hours': 4,
                'venue': 'Room 102',
                'seat_limit': 45,
                'description': 'Advanced Django.',
            },
        )
        self.assertEqual(resp.status_code, 302)
        workshop.refresh_from_db()
        self.assertEqual(workshop.title, 'Django Advanced')

        resp = self.client.post(reverse('workshop_delete', args=[workshop.pk]))
        self.assertEqual(resp.status_code, 302)
        self.assertFalse(Workshop.objects.filter(pk=workshop.pk).exists())

    def test_workshop_form_validation(self):
        self.client.login(username='alice', password='Password123!')
        resp = self.client.post(
            reverse('workshop_create'),
            {
                'title': 'Invalid Workshop',
                'speaker_name': 'Alice',
                'session_date': self.past_date.isoformat(),
                'duration_hours': 20,
                'venue': 'Room 1',
                'seat_limit': 0,
                'description': 'Bad data',
            },
        )
        self.assertEqual(resp.status_code, 200)
        self.assertEqual(Workshop.objects.count(), 0)

    def test_pagination(self):
        for i in range(7):
            Workshop.objects.create(
                title=f'Workshop {i}',
                speaker_name='Speaker',
                session_date=self.future_date,
                duration_hours=2,
                venue='Room',
                seat_limit=20,
                description='Desc',
                created_by=self.user1,
            )
        resp1 = self.client.get(reverse('workshop_list'))
        self.assertEqual(resp1.status_code, 200)
        self.assertEqual(len(resp1.context['page_obj']), 5)

        resp2 = self.client.get(reverse('workshop_list') + '?page=2')
        self.assertEqual(len(resp2.context['page_obj']), 2)

        # Invalid page handled safely
        resp_invalid = self.client.get(reverse('workshop_list') + '?page=abc')
        self.assertEqual(resp_invalid.status_code, 200)
        self.assertEqual(resp_invalid.context['page_obj'].number, 1)

    def test_signup_profile_and_image_validation(self):
        img = make_test_image('pic.png', 'PNG')
        resp = self.client.post(
            reverse('signup'),
            {
                'username': 'charlie',
                'email': 'charlie@example.com',
                'password': 'Password123!',
                'confirm_password': 'Password123!',
                'profile_image': img,
            },
        )
        self.assertEqual(resp.status_code, 302)
        charlie = User.objects.get(username='charlie')
        profile = Profile.objects.get(user=charlie)
        self.assertTrue(bool(profile.profile_image))

        # Invalid extension rejected on profile update
        bad_file = SimpleUploadedFile('bad.txt', b'not an image', content_type='text/plain')
        resp = self.client.post(reverse('profile'), {'profile_image': bad_file})
        self.assertEqual(resp.status_code, 200)

        # Oversized file (>2MB) rejected
        big_file = SimpleUploadedFile(
            'big.jpg', b'x' * (2 * 1024 * 1024 + 10), content_type='image/jpeg'
        )
        resp = self.client.post(reverse('profile'), {'profile_image': big_file})
        self.assertEqual(resp.status_code, 200)

    def test_proposal_submission(self):
        resp = self.client.post(
            reverse('proposal_create'),
            {
                'title': 'Cloud Computing 101',
                'speaker_name': 'Sam',
                'session_date': self.future_date.isoformat(),
                'venue': 'Auditorium',
                'seat_limit': 100,
                'description': 'Intro to cloud.',
                'contact_email': 'sam@example.com',
            },
        )
        self.assertEqual(resp.status_code, 302)
        self.assertEqual(WorkshopProposal.objects.count(), 1)
