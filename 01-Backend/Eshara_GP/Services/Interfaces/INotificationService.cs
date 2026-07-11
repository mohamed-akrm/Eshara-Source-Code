using Eshara_GP.DTOs.Notification;

namespace Eshara_GP.Services.Interfaces
{
    public interface INotificationService
    {
        Task<NotificationResponseDto> CreateAsync(CreateNotificationDto dto);
        Task CreateBulkAsync(List<CreateNotificationDto> dtos);
        Task<List<NotificationResponseDto>> GetUserNotificationsAsync(Guid userId, int page = 1, int pageSize = 20);
        Task<int> GetUnreadCountAsync(Guid userId);
        Task MarkAsReadAsync(Guid notificationId, Guid userId);
        Task MarkAllAsReadAsync(Guid userId);
        Task<NotificationPreferencesDto> GetPreferencesAsync(Guid userId);
        Task UpdatePreferencesAsync(Guid userId, NotificationPreferencesDto dto);
    }
}