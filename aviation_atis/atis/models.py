from django.db import models

class AtisReport(models.Model):
    airport = models.CharField(max_length=4, db_index=True)
    information_letter = models.CharField(max_length=2, blank=True)
    raw_text = models.TextField(blank=True)
    source_timestamp = models.DateTimeField(null=True, blank=True)
    fetched_at = models.DateTimeField(auto_now_add=True)
    source = models.CharField(max_length=80, default="ATIS Relay")

    class Meta:
        ordering = ["-fetched_at"]
        indexes = [models.Index(fields=["airport", "-fetched_at"])]

    def __str__(self):
        return f"{self.airport} ATIS {self.information_letter} @ {self.fetched_at}"
