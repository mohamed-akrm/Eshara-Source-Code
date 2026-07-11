using Eshara_GP.DTOs.Auth;

namespace Eshara_GP.Services.Interfaces
{
    public interface IPasswordResetService
    {
        Task<string> ForgotPasswordAsync(ForgotPasswordDto dto);

        
        Task<string> ResetPasswordAsync(ResetPasswordDto dto);
    }
}
