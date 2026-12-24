from django.contrib import admin
from .models import ContactMessage, CurriculumLead, ModuleWaitlist, NewsletterSubscriber, ScholarshipApplication


@admin.register(CurriculumLead)
class CurriculumLeadAdmin(admin.ModelAdmin):
    list_display = ("email", "source", "created_at")
    list_filter = ("source", "created_at")
    search_fields = ("email",)
    readonly_fields = ("created_at",)
    date_hierarchy = "created_at"


@admin.register(NewsletterSubscriber)
class NewsletterSubscriberAdmin(admin.ModelAdmin):
    list_display = ("email", "created_at")
    search_fields = ("email",)
    readonly_fields = ("created_at",)
    date_hierarchy = "created_at"


@admin.register(ModuleWaitlist)
class ModuleWaitlistAdmin(admin.ModelAdmin):
    list_display = ("email", "created_at")
    search_fields = ("email",)
    readonly_fields = ("created_at",)
    date_hierarchy = "created_at"


@admin.register(ContactMessage)
class ContactMessageAdmin(admin.ModelAdmin):
    list_display = ("name", "email", "submitted_at", "path", "source")
    list_filter = ("submitted_at", "path", "source")
    search_fields = ("name", "email", "message", "path", "source")
    readonly_fields = ("submitted_at", "path", "source")

    fieldsets = (
        (None, {"fields": ("name", "email", "message")}),
        ("Context", {"fields": ("path", "source", "submitted_at")}),
    )


@admin.register(ScholarshipApplication)
class ScholarshipApplicationAdmin(admin.ModelAdmin):
    list_display = ("parent_name", "email", "exam", "status", "submitted_at")
    list_filter = ("status", "exam")
    search_fields = ("parent_name", "email", "school")
    readonly_fields = ("submitted_at",)
