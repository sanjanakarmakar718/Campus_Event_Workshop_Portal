import io
from datetime import timedelta

from django.contrib.auth.models import User
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase, override_settings
from django.urls import reverse
from django.utils import timezone
from PIL import Image

from .models import Notification, Profile, Workshop, WorkshopProposal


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

        # Profile page displays image without "Currently:" or Clear checkbox
        self.client.force_login(new_user)
        profile_resp = self.client.get(reverse('profile'))
        self.assertEqual(profile_resp.status_code, 200)
        self.assertContains(profile_resp, new_user.profile.profile_image.url)
        self.assertNotContains(profile_resp, 'Currently:')
        self.assertNotContains(profile_resp, 'profile_image-clear')

        # Uploading a new valid image updates the profile image
        new_img = make_test_image('updated.jpg', 'JPEG')
        update_resp = self.client.post(reverse('profile'), {'profile_image': new_img})
        self.assertRedirects(update_resp, reverse('profile'))
        new_user.profile.refresh_from_db()
        self.assertIn('updated', new_user.profile.profile_image.name)

        # Invalid extension still rejected
        bad_file = make_test_image('bad.gif', 'GIF')
        bad_resp = self.client.post(reverse('profile'), {'profile_image': bad_file})
        self.assertEqual(bad_resp.status_code, 200)
        self.assertContains(bad_resp, 'Unsupported image format')

        # Proposal submission works & coordinator can view
        self.client.force_login(new_user)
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
        self.assertEqual(WorkshopProposal.objects.first().submitted_by, new_user)

        self.client.force_login(self.coordinator)
        prop_list = self.client.get(reverse('proposal_list'))
        self.assertEqual(prop_list.status_code, 200)
        self.assertContains(prop_list, 'Robotics 101')


class ProposalApprovalAndNotificationTests(TestCase):
    def setUp(self):
        self.student1 = User.objects.create_user(
            username='alice', email='alice@example.com', password='Password123!'
        )
        Profile.objects.create(user=self.student1, role=Profile.ROLE_STUDENT)

        self.student2 = User.objects.create_user(
            username='bob', email='bob@example.com', password='Password123!'
        )
        Profile.objects.create(user=self.student2, role=Profile.ROLE_STUDENT)

        self.coordinator = User.objects.get(username='coordinator')
        self.future_date = timezone.localdate() + timedelta(days=7)

    def test_accept_proposal_creates_workshop_notifies_and_prevents_duplicate(self):
        self.client.force_login(self.student1)
        self.client.post(
            reverse('proposal_create'),
            {
                'title': 'Python for Data Science',
                'speaker_name': 'Alice',
                'session_date': self.future_date.isoformat(),
                'venue': 'Room 301',
                'seat_limit': 60,
                'description': 'Hands-on data science.',
                'contact_email': 'alice@example.com',
            },
        )
        proposal = WorkshopProposal.objects.get(title='Python for Data Science')
        self.assertEqual(proposal.submitted_by, self.student1)

        # Student cannot accept or reject
        self.assertEqual(
            self.client.post(reverse('proposal_accept', args=[proposal.pk])).status_code,
            403,
        )
        self.assertEqual(
            self.client.post(reverse('proposal_reject', args=[proposal.pk])).status_code,
            403,
        )

        # Coordinator accepts proposal
        self.client.force_login(self.coordinator)
        resp = self.client.post(reverse('proposal_accept', args=[proposal.pk]))
        self.assertRedirects(resp, reverse('proposal_list'))

        # Workshop created, proposal deleted, notification created
        self.assertEqual(Workshop.objects.filter(title='Python for Data Science').count(), 1)
        workshop = Workshop.objects.get(title='Python for Data Science')
        self.assertEqual(workshop.created_by, self.coordinator)
        self.assertFalse(WorkshopProposal.objects.filter(pk=proposal.pk).exists())

        notif = Notification.objects.get(user=self.student1)
        self.assertEqual(notif.notification_type, Notification.TYPE_ACCEPTED)
        self.assertFalse(notif.is_read)

        # Duplicate approval does not create duplicate workshop
        dup_resp = self.client.post(reverse('proposal_accept', args=[proposal.pk]))
        self.assertEqual(dup_resp.status_code, 404)
        self.assertEqual(Workshop.objects.filter(title='Python for Data Science').count(), 1)

    def test_reject_proposal_notifies_and_notification_privacy(self):
        proposal = WorkshopProposal.objects.create(
            title='Rejected Topic',
            speaker_name='Alice',
            session_date=self.future_date,
            venue='Room 10',
            seat_limit=25,
            description='Topic.',
            contact_email='alice@example.com',
            submitted_by=self.student1,
        )

        self.client.force_login(self.coordinator)
        resp = self.client.post(reverse('proposal_reject', args=[proposal.pk]))
        self.assertRedirects(resp, reverse('proposal_list'))
        self.assertFalse(WorkshopProposal.objects.filter(pk=proposal.pk).exists())
        self.assertEqual(Workshop.objects.filter(title='Rejected Topic').count(), 0)

        notif = Notification.objects.get(user=self.student1)
        self.assertEqual(notif.notification_type, Notification.TYPE_REJECTED)

        # Other student cannot see or mark student1's notification as read
        self.client.force_login(self.student2)
        other_list = self.client.get(reverse('notifications'))
        self.assertNotContains(other_list, 'Rejected Topic')
        self.assertEqual(
            self.client.post(reverse('notification_mark_read', args=[notif.pk])).status_code,
            404,
        )

        # Owner can view and mark notification as read
        self.client.force_login(self.student1)
        own_list = self.client.get(reverse('notifications'))
        self.assertContains(own_list, 'Rejected Topic')
        mark_resp = self.client.post(reverse('notification_mark_read', args=[notif.pk]))
        self.assertRedirects(mark_resp, reverse('notifications'))
        notif.refresh_from_db()
        self.assertTrue(notif.is_read)

    @override_settings(DEBUG=False)
    def test_profile_default_avatar_and_media_serving_when_debug_false(self):
        # Student without profile image sees default avatar
        self.client.force_login(self.student1)
        resp = self.client.get(reverse('profile'))
        self.assertEqual(resp.status_code, 200)
        self.assertContains(resp, 'default-avatar')

        # Upload image and verify its /media/... URL returns HTTP 200 even with DEBUG=False
        img = make_test_image('render_test.png', 'PNG')
        upload_resp = self.client.post(reverse('profile'), {'profile_image': img})
        self.assertRedirects(upload_resp, reverse('profile'))

        self.student1.profile.refresh_from_db()
        img_url = self.student1.profile.profile_image.url
        media_resp = self.client.get(img_url)
        self.assertEqual(media_resp.status_code, 200)
        b''.join(media_resp.streaming_content)
        media_resp.close()
