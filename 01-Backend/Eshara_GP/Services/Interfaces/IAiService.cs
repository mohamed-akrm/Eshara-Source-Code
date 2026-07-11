using Eshara_GP.DTOs.Translation;

namespace Eshara_GP.Services.Interfaces
{
    public interface IAiService
    {
        Task<AvatarResponse> TextToSignAsync(string text, string jobId);

        Task<string> SignToTextAsync(IFormFile videoFile);
    }
}
