using Eshara_GP.Data;
using Eshara_GP.DTOs.Notification;
using Eshara_GP.Models;
using Eshara_GP.Services.Interfaces;
using Microsoft.EntityFrameworkCore;

namespace Eshara_GP.Services.Implementations
{
    public class NotificationService : INotificationService
    {
        private readonly AppDbContext _context;

        public NotificationService(AppDbContext context)
        {
            _context = context;
        }

        public async Task<NotificationResponseDto> CreateAsync(CreateNotificationDto dto)
        {
            var notification = new Notification
            {
                Id = Guid.NewGuid(),
                UserId = dto.UserId,
                NotificationType = dto.Type,
                Title = dto.Title,
                Body = dto.Body,
                RelatedEntityType = dto.RelatedEntityType,
                RelatedEntityId = dto.RelatedEntityId,
                IsRead = false,
                CreatedAt = DateTime.UtcNow
            };

            _context.Notifications.Add(notification);
            await _context.SaveChangesAsync();

            return MapToDto(notification);
        }

        public async Task CreateBulkAsync(List<CreateNotificationDto> dtos)
        {
            var notifications = dtos.Select(dto => new Notification
            {
                Id = Guid.NewGuid(),
                UserId = dto.UserId,
                NotificationType = dto.Type,
                Title = dto.Title,
                Body = dto.Body,
                RelatedEntityType = dto.RelatedEntityType,
                RelatedEntityId = dto.RelatedEntityId,
                IsRead = false,
                CreatedAt = DateTime.UtcNow
            }).ToList();

            _context.Notifications.AddRange(notifications);
            await _context.SaveChangesAsync();
        }

        public async Task<List<NotificationResponseDto>> GetUserNotificationsAsync(Guid userId, int page = 1, int pageSize = 20)
        {
            var query = _context.Notifications
                .Where(n => n.UserId == userId)
                .OrderByDescending(n => n.CreatedAt);

            var total = await query.CountAsync();
            var notifications = await query
                .Skip((page - 1) * pageSize)
                .Take(pageSize)
                .ToListAsync();

            return notifications.Select(MapToDto).ToList();
        }

        public async Task<int> GetUnreadCountAsync(Guid userId)
        {
            return await _context.Notifications
                .Where(n => n.UserId == userId && !n.IsRead)
                .CountAsync();
        }

        public async Task MarkAsReadAsync(Guid notificationId, Guid userId)
        {
            var notification = await _context.Notifications
                .FirstOrDefaultAsync(n => n.Id == notificationId && n.UserId == userId);

            if (notification != null && !notification.IsRead)
            {
                notification.IsRead = true;
                notification.ReadAt = DateTime.UtcNow;
                await _context.SaveChangesAsync();
            }
        }

        public async Task MarkAllAsReadAsync(Guid userId)
        {
            var notifications = await _context.Notifications
                .Where(n => n.UserId == userId && !n.IsRead)
                .ToListAsync();

            foreach (var n in notifications)
            {
                n.IsRead = true;
                n.ReadAt = DateTime.UtcNow;
            }

            await _context.SaveChangesAsync();
        }

        public async Task<NotificationPreferencesDto> GetPreferencesAsync(Guid userId)
        {
            var prefs = await _context.UserNotificationPreferences
                .FirstOrDefaultAsync(p => p.UserId == userId);

            if (prefs == null)
            {
                return new NotificationPreferencesDto();
            }

            return new NotificationPreferencesDto
            {
                DictionaryUpdatesEnabled = prefs.DictionaryUpdatesEnabled,
                RequestStatusUpdatesEnabled = prefs.RequestStatusUpdatesEnabled,
                PushNotificationsEnabled = prefs.PushNotificationsEnabled
            };
        }

        public async Task UpdatePreferencesAsync(Guid userId, NotificationPreferencesDto dto)
        {
            var prefs = await _context.UserNotificationPreferences
                .FirstOrDefaultAsync(p => p.UserId == userId);

            if (prefs == null)
            {
                prefs = new UserNotificationPreference
                {
                    Id = Guid.NewGuid(),
                    UserId = userId,
                    DictionaryUpdatesEnabled = dto.DictionaryUpdatesEnabled,
                    RequestStatusUpdatesEnabled = dto.RequestStatusUpdatesEnabled,
                    PushNotificationsEnabled = dto.PushNotificationsEnabled,
                    CreatedAt = DateTime.UtcNow,
                    UpdatedAt = DateTime.UtcNow
                };
                _context.UserNotificationPreferences.Add(prefs);
            }
            else
            {
                prefs.DictionaryUpdatesEnabled = dto.DictionaryUpdatesEnabled;
                prefs.RequestStatusUpdatesEnabled = dto.RequestStatusUpdatesEnabled;
                prefs.PushNotificationsEnabled = dto.PushNotificationsEnabled;
                prefs.UpdatedAt = DateTime.UtcNow;
            }

            await _context.SaveChangesAsync();
        }

        private static NotificationResponseDto MapToDto(Notification n)
        {
            return new NotificationResponseDto
            {
                Id = n.Id,
                Type = n.NotificationType,
                Title = n.Title,
                Body = n.Body,
                IsRead = n.IsRead,
                RelatedEntityType = n.RelatedEntityType,
                RelatedEntityId = n.RelatedEntityId,
                CreatedAt = n.CreatedAt
            };
        }
    }
}