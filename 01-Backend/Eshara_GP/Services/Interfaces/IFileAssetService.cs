using Eshara_GP.Models;

namespace Eshara_GP.Services.Interfaces
{
    public interface IFileAssetService
    {
        Task<FileAsset> UploadVideoAsync(IFormFile file, string fileName, string fileRole, Guid ownerUserId);
        Task<FileAsset> CopyVideoAsync(Guid sourceFileAssetId, string newFileRole);
    }
}