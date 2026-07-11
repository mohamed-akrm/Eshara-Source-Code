namespace Eshara_GP.DTOs.Notification
{
    public class NotificationPreferencesDto
    {
        public bool DictionaryUpdatesEnabled { get; set; } = true;
        public bool RequestStatusUpdatesEnabled { get; set; } = true;
        public bool PushNotificationsEnabled { get; set; } = false;
    }
}