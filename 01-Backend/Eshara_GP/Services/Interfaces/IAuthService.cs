using Eshara_GP.DTOs.Auth;

namespace Eshara_GP.Services.Interfaces
{
    public interface IAuthService
    {
        Task<string> RegisterAsync(RegisterDto dto);
        Task<string> VerifyEmailAsync(string email, string code);
        Task<string> LoginAsync(LoginDto dto);
    }
}