import io
import os

from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase
from PIL import Image

from .forms import CustomerProfileForm

DATA = {
    'first_name': 'Ivan', 'last_name': 'Petrenko',
    'phone': '0501234567', 'address': 'Shevchenka 1', 'city': 'Kyiv',
}


def make_image(name: str, fmt: str, size: tuple[int, int] = (10, 10), noise: bool = False) -> SimpleUploadedFile:
    """Test image"""
    if noise:
        image = Image.frombytes('RGB', size, os.urandom(size[0] * size[1] * 3))
    else:
        image = Image.new('RGB', size, 'red')
    buffer = io.BytesIO()
    image.save(buffer, fmt)
    return SimpleUploadedFile(name, buffer.getvalue())


class CustomerProfileFormTests(TestCase):
    """Avatar tests"""

    def test_labels(self) -> None:
        form = CustomerProfileForm()
        self.assertEqual(form.fields['address'].label, 'Адреса доставки')
        self.assertEqual(form.fields['avatar'].label, 'Avatar')

    def test_without_avatar(self) -> None:
        self.assertTrue(CustomerProfileForm(DATA).is_valid())

    def test_png_ok(self) -> None:
        form = CustomerProfileForm(DATA, {'avatar': make_image('me.PNG', 'PNG')})
        self.assertTrue(form.is_valid(), form.errors)

    def test_gif_rejected(self) -> None:
        form = CustomerProfileForm(DATA, {'avatar': make_image('me.gif', 'GIF')})
        self.assertFalse(form.is_valid())
        self.assertEqual(form.errors['avatar'], ['Дозволені лише формати зображень: JPG, PNG, WEBP'])

    def test_big_file_rejected(self) -> None:
        avatar = make_image('big.png', 'PNG', (1000, 1000), noise=True)
        self.assertGreater(avatar.size, 2 * 1024 * 1024)
        form = CustomerProfileForm(DATA, {'avatar': avatar})
        self.assertFalse(form.is_valid())
        self.assertEqual(form.errors['avatar'], ['Розмір файлу не повинен перевищувати 2Мб'])

    def test_not_image_rejected(self) -> None:
        form = CustomerProfileForm(DATA, {'avatar': SimpleUploadedFile('virus.png', b'not an image')})
        self.assertFalse(form.is_valid())
        self.assertIn('avatar', form.errors)
