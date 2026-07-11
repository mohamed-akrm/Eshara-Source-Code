using Eshara_GP.Data;
using Eshara_GP.DTOs.Dictionary;
using Eshara_GP.Models;
using Eshara_GP.Services.Interfaces;
using Microsoft.EntityFrameworkCore;

namespace Eshara_GP.Services.Implementations
{
    public class WordService : IWordService
    {
        private readonly AppDbContext _context;
        private readonly IFileAssetService _fileAssetService;

        public WordService(AppDbContext context, IFileAssetService fileAssetService)
        {
            _context = context;
            _fileAssetService = fileAssetService;
        }

        public async Task<DictionaryItemResponseDto> AddWordAsync(AddDictionaryItemDto dto, Guid adminUserId)
        {
            var existingWord = await _context.DictionaryItems
                .FirstOrDefaultAsync(w => w.ArabicMeaning == dto.ArabicMeaning && w.IsActive == true);
            if (existingWord != null)
                throw new Exception("Word already exists in dictionary.");

            FileAsset? fileAsset = null;
            if (dto.VideoFile != null)
            {
                fileAsset = await _fileAssetService.UploadVideoAsync(
                    dto.VideoFile,
                    dto.ArabicMeaning,
                    "dictionary_item_video",
                    adminUserId);
            }

            var word = new DictionaryItem
            {
                Id = Guid.NewGuid(),
                ArabicMeaning = dto.ArabicMeaning,
                NormalizedArabicMeaning = dto.ArabicMeaning.ToLower(),
                Gloss = dto.Gloss,
                LanguageVariant = dto.LanguageVariant,
                Description = dto.Description,
                SignVideoAssetId = fileAsset?.Id ?? Guid.Empty,
                CreatedByUserId = adminUserId,
                CategoryId = dto.CategoryId,
                CreatedAt = DateTime.UtcNow,
                UpdatedAt = DateTime.UtcNow,
                IsActive = true
            };

            _context.DictionaryItems.Add(word);
            await _context.SaveChangesAsync();

            return new DictionaryItemResponseDto
            {
                Id = word.Id,
                ArabicMeaning = word.ArabicMeaning,
                Gloss = word.Gloss,
                VideoUrl = fileAsset?.StorageKey,
                Description = word.Description,
                LanguageVariant = word.LanguageVariant,
                IsActive = word.IsActive,
                CreatedAt = word.CreatedAt
            };
        }

        public async Task<List<DictionaryItemResponseDto>> GetAllWordsAsync(bool includeInactive = false, Guid? categoryId = null)
        {
            var query = _context.DictionaryItems
                .Include(w => w.SignVideoAsset)
                .Include(w => w.Category)
                .AsQueryable();

            if (categoryId.HasValue)
                query = query.Where(w => w.CategoryId == categoryId.Value);

            if (!includeInactive)
                query = query.Where(w => w.IsActive == true);

            var words = await query
                .OrderBy(w => w.ArabicMeaning)
                .Select(w => new DictionaryItemResponseDto
                {
                    Id = w.Id,
                    ArabicMeaning = w.ArabicMeaning,
                    Gloss = w.Gloss,
                    VideoUrl = w.SignVideoAsset != null ? w.SignVideoAsset.StorageKey : null,
                    Description = w.Description,
                    LanguageVariant = w.LanguageVariant,
                    IsActive = w.IsActive,
                    CreatedAt = w.CreatedAt
                })
                .ToListAsync();

            return words;
        }

        public async Task<DictionaryItemResponseDto?> GetWordByIdAsync(Guid id)
        {
            var word = await _context.DictionaryItems
                .Include(w => w.SignVideoAsset)
                .Include(w => w.Category)
                .FirstOrDefaultAsync(w => w.Id == id);

            if (word == null)
                return null;

            return new DictionaryItemResponseDto
            {
                Id = word.Id,
                ArabicMeaning = word.ArabicMeaning,
                Gloss = word.Gloss,
                VideoUrl = word.SignVideoAsset != null ? word.SignVideoAsset.StorageKey : null,
                Description = word.Description,
                LanguageVariant = word.LanguageVariant,
                IsActive = word.IsActive,
                CreatedAt = word.CreatedAt
            };
        }

        public async Task<DictionaryItemResponseDto> UpdateWordAsync(Guid id, UpdateDictionaryItemDto dto)
        {
            var word = await _context.DictionaryItems.FindAsync(id);
            if (word == null)
                throw new Exception("Word not found.");

            if (!string.IsNullOrEmpty(dto.ArabicMeaning))
            {
                word.ArabicMeaning = dto.ArabicMeaning;
                word.NormalizedArabicMeaning = dto.ArabicMeaning.ToLower();
            }

            if (!string.IsNullOrEmpty(dto.Gloss))
                word.Gloss = dto.Gloss;

            if (!string.IsNullOrEmpty(dto.Description))
                word.Description = dto.Description;

            word.IsActive = dto.IsActive;
            word.UpdatedAt = DateTime.UtcNow;

            await _context.SaveChangesAsync();

            return new DictionaryItemResponseDto
            {
                Id = word.Id,
                ArabicMeaning = word.ArabicMeaning,
                Gloss = word.Gloss,
                VideoUrl = word.SignVideoAsset != null ? word.SignVideoAsset.StorageKey : null,
                Description = word.Description,
                LanguageVariant = word.LanguageVariant,
                IsActive = word.IsActive,
                CreatedAt = word.CreatedAt
            };
        }

        public async Task DeleteWordAsync(Guid id)
        {
            var word = await _context.DictionaryItems.FindAsync(id);
            if (word == null)
                throw new Exception("Word not found.");

            word.IsActive = false;
            word.DeletedAt = DateTime.UtcNow;
            word.UpdatedAt = DateTime.UtcNow;

            await _context.SaveChangesAsync();
        }

        public async Task<List<DictionaryItemResponseDto>> SearchWordsAsync(string searchText)
        {
            var words = await _context.DictionaryItems
                .Include(w => w.SignVideoAsset)
                .Where(w => w.IsActive == true &&
                            (w.ArabicMeaning.Contains(searchText) ||
                             w.NormalizedArabicMeaning.Contains(searchText.ToLower()) ||
                             w.Gloss.Contains(searchText)))
                .OrderBy(w => w.ArabicMeaning)
                .Select(w => new DictionaryItemResponseDto
                {
                    Id = w.Id,
                    ArabicMeaning = w.ArabicMeaning,
                    Gloss = w.Gloss,
                    VideoUrl = w.SignVideoAsset != null ? w.SignVideoAsset.StorageKey : null,
                    Description = w.Description,
                    LanguageVariant = w.LanguageVariant,
                    IsActive = w.IsActive,
                    CreatedAt = w.CreatedAt
                })
                .ToListAsync();

            return words;
        }
    }
}