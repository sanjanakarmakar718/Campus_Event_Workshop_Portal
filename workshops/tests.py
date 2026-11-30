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
    img = Image.new('RGB', size, color='gold')
    img.save(buffer, format=fmt)
    buffer.seek(0)
    return SimpleUploadedFile(name, buffer.read(), content_type=f'image/{fmt.lower()}')


class WorkshopPortalRoleTests(TestCase):
    def setUp(self):
        self.student = User.objects.create_user(
            username='student1', email='student1@example.com', password='Password123!'
        )
        Profile.objects.create(user=self.student, role=Profile.ROLE_STUDENT)

        self.coordinator = User.objects.get(username='coordinator')
        self.today = timezone.localdate()
        self.future_date = self.today + timedelta(days=5)
        self.past_date = self.today - timedelta(days=5)

    def test_student_login_and_cannot_spoof_coordinator(self):
        # Student cannot log in by selecting coordinator role
        resp = self.client.post(
            reverse('login'),
            {'role': 'coordinator', 'username': 'student1', 'password': 'Password123!'},
        )
        self.assertEqual(resp.status_code, 200)
        self.assertFalse(resp.wsgi_request.user.is_authenticated)

        # Student can log in as student
        resp = self.client.post(
            reverse('login'),
            {'role': 'student', 'username': 'student1', 'password': 'Password123!'},
        )
        self.assertRedirects(resp, reverse('home'))

    def test_student_permissions_readonly(self):
        workshop = Workshop.objects.create(
            title='Gold Theme Workshop',
            speaker_name='Dr. Gold',
            session_date=self.future_date,
            duration_hours=2,
            venue='Main Hall',
            seat_limit=50,
            description='Learn about campus events.',
            created_by=self.coordinator,
        )
        self.client.force_login(self.student)

        # Student can view home & workshops (gold theme + no CRUD buttons)
        home_resp = self.client.get(reverse('home'))
        self.assertEqual(home_resp.status_code, 200)
        self.assertContains(home_resp, 'Welcome, Student!')
        self.assertNotContains(home_resp, reverse('workshop_create'))

        list_resp = self.client.get(reverse('workshop_list'))
        self.assertEqual(list_resp.status_code, 200)
        self.assertContains(list_resp, 'Gold Theme Workshop')
        self.assertNotContains(list_resp, reverse('workshop_update', args=[workshop.pk]))
        self.assertNotContains(list_resp, reverse('workshop_delete', args=[workshop.pk]))

        # Student blocked from create, update, delete, dashboard, proposal_list
        self.assertEqual(self.client.get(reverse('workshop_create')).status_code, 403)
        self.assertEqual(
            self.client.get(reverse('workshop_update', args=[workshop.pk])).status_code, 403
        )
        self.assertEqual(
            self.client.post(reverse('workshop_delete', args=[workshop.pk])).status_code, 403
        )
        self.assertEqual(self.client.get(reverse('coordinator_dashboard')).status_code, 403)
        self.assertEqual(self.client.get(reverse('proposal_list')).status_code, 403)

    def test_coordinator_login_crud_and_dashboard(self):
        resp = self.client.post(
            reverse('login'),
            {'role': 'coordinator', 'username': 'coordinator', 'password': 'admin@123'},
        )
        self.assertRedirects(resp, reverse('coordinator_dashboard'))

        # Create workshop (future date)
        resp = self.client.post(
            reverse('workshop_create'),
            {
                'title': 'Django Security',
                'speaker_name': 'Coord',
                'session_date': self.future_date.isoformat(),
                'duration_hours': 3,
                'venue': 'Room 201',
                'seat_limit': 40,
                'description': 'Security workshop.',
            },
        )
        self.assertEqual(resp.status_code, 302)
        workshop = Workshop.objects.get(title='Django Security')

        # Edit workshop (today's date accepted)
        resp = self.client.post(
            reverse('workshop_update', args=[workshop.pk]),
            {
                'title': 'Django Security Updated',
                'speaker_name': 'Coord',
                'session_date': self.today.isoformat(),
                'duration_hours': 4,
                'venue': 'Room 202',
                'seat_limit': 45,
                'description': 'Updated description.',
            },
        )
        self.assertEqual(resp.status_code, 302)
        workshop.refresh_from_db()
        self.assertEqual(workshop.title, 'Django Security Updated')
        self.assertEqual(workshop.session_date, self.today)

        # Dashboard shows counts
        dash_resp = self.client.get(reverse('coordinator_dashboard'))
        self.assertEqual(dash_resp.status_code, 200)
        self.assertEqual(dash_resp.context['total_workshops'], 1)
        self.assertEqual(dash_resp.context['upcoming_workshops'], 1)

        # Delete workshop
        del_resp = self.client.post(reverse('workshop_delete', args=[workshop.pk]))
        self.assertEqual(del_resp.status_code, 302)
        self.assertFalse(Workshop.objects.filter(pk=workshop.pk).exists())

    def test_date_picker_min_and_server_side_validation(self):
        self.client.force_login(self.coordinator)

        # Date picker has min=today
        form_resp = self.client.get(reverse('workshop_create'))
        self.assertEqual(form_resp.status_code, 200)
        self.assertContains(form_resp, f'min="{self.today.isoformat()}"')

        # Past date rejected on create
        bad_create = self.client.post(
            reverse('workshop_create'),
            {
                'title': 'Past Event',
                'speaker_name': 'Coord',
                'session_date': self.past_date.isoformat(),
                'duration_hours': 2,
                'venue': 'Hall',
                'seat_limit': 20,
                'description': 'Past.',
            },
        )
        self.assertEqual(bad_create.status_code, 200)
        self.assertEqual(Workshop.objects.count(), 0)

        # Past date also rejected on edit
        workshop = Workshop.objects.create(
            title='Valid Event',
            speaker_name='Coord',
            session_date=self.future_date,
            duration_hours=2,
            venue='Hall',
            seat_limit=20,
            description='Valid.',
            created_by=self.coordinator,
        )
        bad_edit = self.client.post(
            reverse('workshop_update', args=[workshop.pk]),
            {
                'title': 'Valid Event',
                'speaker_name': 'Coord',
                'session_date': self.past_date.isoformat(),
                'duration_hours': 2,
                'venue': 'Hall',
                'seat_limit': 20,
                'description': 'Past.',
            },
        )
        self.assertEqual(bad_edit.status_code, 200)
        workshop.refresh_from_db()
        self.assertEqual(workshop.session_date, self.future_date)

    def test_pagination_profile_image_and_proposals(self):
        # Pagination (5 per page)
        for i in range(7):
            Workshop.objects.create(
                title=f'Workshop {i}',
                speaker_name='Speaker',
                session_date=self.future_date,
                duration_hours=2,
                venue='Room',
                seat_limit=20,
                description='Desc',
                created_by=self.coordinator,
            )
        p1 = self.client.get(reverse('workshop_list'))
        self.assertEqual(len(p1.context['page_obj']), 5)
        p2 = self.client.get(reverse('workshop_list') + '?page=2')
        self.assertEqual(len(p2.context['page_obj']), 2)
        p_invalid = self.client.get(reverse('workshop_list') + '?page=invalid')
        self.assertEqual(p_invalid.context['page_obj'].number, 1)

        # Signup creates student role + profile image
        img = make_test_image('pic.png', 'PNG')
        signup_resp = self.client.post(
            reverse('signup'),
            {
                'username': 'newstudent',
                'email': 'new@example.com',
                'password': 'Password123!',
                'confirm_password': 'Password123!',
                'profile_image': img,
            },
        )
        self.assertEqual(signup_resp.status_code, 302)
        new_user = User.objects.get(username='newstudent')
        self.assertEqual(new_user.profile.role, Profile.ROLE_STUDENT)
        self.assertTrue(bool(new_user.profile.profile_image))

        # Proposal submission works & coordinator can view
        prop_resp = self.client.post(
            reverse('proposal_create'),
            {
                'title': 'Robotics 101',
                'speaker_name': 'Sam',
                'session_date': self.future_date.isoformat(),
                'venue': 'Lab 1',
                'seat_limit': 30,
                'description': 'Build a bot.',
                'contact_email': 'sam@example.com',
            },
        )
        self.assertEqual(prop_resp.status_code, 302)
        self.assertEqual(WorkshopProposal.objects.count(), 1)

        self.client.force_login(self.coordinator)
        prop_list = self.client.get(reverse('proposal_list'))
        self.assertEqual(prop_list.status_code, 200)
        self.assertContains(prop_list, 'Robotics 101')
