from django.db import models

class Comment(models.Model):
    username = models.CharField(max_length=100, blank=True, null=True)
    lat = models.FloatField()
    lon = models.FloatField()
    city = models.CharField(max_length=100, blank=True, null=True)
    message = models.TextField()
    timestamp = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f"{self.username or 'Anonymous'} - {self.city or 'Unknown'}: {self.message[:50]}"
