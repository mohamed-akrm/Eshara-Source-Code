using Eshara_GP.Data;
using Eshara_GP.Models;
using Eshara_GP.Services.Interfaces;

namespace Eshara_GP.Services.Implementations
{
    public class FileAssetService : IFileAssetService
    {
        private readonly AppDbContext _context;
        private readonly IWebHostEnvironment _env;

        public FileAssetService(AppDbContext context, IWebHostEnvironment env)
        {
            _context = context;
            _env = env;
        }

        public async Task<FileAsset> UploadVideoAsync(IFormFile file, string fileName, string fileRole, Guid ownerUserId)
        {
            var uploadsFolder = Path.Combine(Directory.GetCurrentDirectory(), "uploads");
            if (!Directory.Exists(uploadsFolder))
                Directory.CreateDirectory(uploadsFolder);

            var safeFileName = $"{Guid.NewGuid()}_{file.FileName}";
            var filePath = Path.Combine(uploadsFolder, safeFileName);

            using (var stream = new FileStream(filePath, FileMode.Create))
            {
                await file.CopyToAsync(stream);
            }

            var fileAsset = new FileAsset
            {
                Id = Guid.NewGuid(),
                OwnerUserId = ownerUserId,
                FileRole = fileRole,
                StorageProvider = "local",
                StorageKey = $"/uploads/{safeFileName}",
                OriginalFileName = file.FileName,
                MimeType = file.ContentType,
                FileExtension = Path.GetExtension(file.FileName),
                FileSizeBytes = file.Length,
                FileStatus = "active",
                CreatedAt = DateTime.UtcNow,
                UpdatedAt = DateTime.UtcNow
            };

            _context.FileAssets.Add(fileAsset);
            await _context.SaveChangesAsync();

            return fileAsset;
        }
        public async Task<FileAsset> CopyVideoAsync(Guid sourceFileAssetId, string newFileRole)
        {
            // 1. Get the original file asset
            var sourceAsset = await _context.FileAssets.FindAsync(sourceFileAssetId);
            if (sourceAsset == null)
                throw new Exception("Source video not found.");

            // 2. Create a new FileAsset entry (same StorageKey, new role)
            var newAsset = new FileAsset
            {
                Id = Guid.NewGuid(),
                OwnerUserId = sourceAsset.OwnerUserId,
                FileRole = newFileRole,
                StorageProvider = sourceAsset.StorageProvider,
                StorageKey = sourceAsset.StorageKey,   // reuse the same file path
                OriginalFileName = sourceAsset.OriginalFileName,
                MimeType = sourceAsset.MimeType,
                FileExtension = sourceAsset.FileExtension,
                FileSizeBytes = sourceAsset.FileSizeBytes,
                FileStatus = "active",
                CreatedAt = DateTime.UtcNow,
                UpdatedAt = DateTime.UtcNow
            };

            _context.FileAssets.Add(newAsset);
            await _context.SaveChangesAsync();

            return newAsset;
        }
    }
}