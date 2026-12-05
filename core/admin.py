from django.contrib import admin

from .models import Article, Conversion, Click, Lead, Post, Project, Promo, Setting


class LeadAdmin(admin.ModelAdmin):
    list_display = ("name", "phone", "status", "project", "created")
    list_filter = ("status", "project")
    search_fields = ("name", "phone")


class ArticleAdmin(admin.ModelAdmin):
    list_display = ("title", "project", "published", "created")
    list_filter = ("published", "project")
    search_fields = ("title",)


class ConversionAdmin(admin.ModelAdmin):
    list_display = ("project", "kind", "value", "post", "at")
    list_filter = ("kind", "project")


class PostAdmin(admin.ModelAdmin):
    list_display = ("text", "project", "channel", "scheduled_for", "status")
    list_filter = ("status", "channel", "project")


admin.site.register(Project)
admin.site.register(Post, PostAdmin)
admin.site.register(Click)
admin.site.register(Conversion, ConversionAdmin)
admin.site.register(Lead, LeadAdmin)
admin.site.register(Promo)
admin.site.register(Article, ArticleAdmin)
admin.site.register(Setting)
