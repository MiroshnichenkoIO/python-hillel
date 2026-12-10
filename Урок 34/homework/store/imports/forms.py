from django import forms
from django.core.files.uploadedfile import UploadedFile
from django.utils.translation import gettext_lazy as _
from rest_framework.utils import json

from .serializers import BatchSerializer
from .services import first_message


class UploadForm(forms.Form):
    """Файл JSON."""

    file = forms.FileField(label=_("Файл JSON"))

    def clean_file(self) -> UploadedFile:
        """Перевірити файл."""
        file = self.cleaned_data["file"]
        try:
            data = json.loads(file.read())
        except ValueError:
            raise forms.ValidationError(_("Це не JSON"))
        serializer = BatchSerializer(data=data)
        if not serializer.is_valid():
            raise forms.ValidationError(
                [
                    f"{field}: {first_message(messages)}"
                    for field, messages in serializer.errors.items()
                ]
            )
        self.cleaned_data["batch"] = serializer.validated_data
        return file
