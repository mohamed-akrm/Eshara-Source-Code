
namespace Eshara_GP.Services.Interfaces
{
    public interface IEmailService
    {
        Task SendVerificationCodeAsync(string email, string code);
        Task SendPasswordResetEmailAsync(string email, string token); // NEW
    }
}