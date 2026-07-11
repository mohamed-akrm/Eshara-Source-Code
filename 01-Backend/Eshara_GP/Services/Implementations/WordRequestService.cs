using Eshara_GP.Data;
using Eshara_GP.DTOs.Notification;
using Eshara_GP.DTOs.WordRequest;
using Eshara_GP.Models;
using Eshara_GP.Services.Interfaces;
using Microsoft.EntityFrameworkCore;

namespace Eshara_GP.Services.Implementations
{
    public class WordRequestService : IWordRequestService
    {
        private readonly AppDbContext _context;
        private readonly IFileAssetService _fileAssetService;
        private readonly INotificationService _notificationService;

        public WordRequestService(
            AppDbContext context,
            IFileAssetService fileAssetService,
            INotificationService notificationService)
        {
            _context = context;
            _fileAssetService = fileAssetService;
            _notificationService = notificationService;
        }

        public async Task<WordRequestResponseDto> AddRequestAsync(AddWordRequestDto dto, Guid userId)
        {
            var user = await _context.Users.FindAsync(userId);
            if (user == null) throw new Exception("User not found.");
            if (user.Role == "admin")
                throw new Exception("Admins cannot submit word requests.");

            var existingWord = await _context.DictionaryItems
                .FirstOrDefaultAsync(w => w.ArabicMeaning == dto.ArabicMeaning && w.IsActive == true);
            if (existingWord != null)
                throw new Exception("Word already exists.");

            var fileAsset = await _fileAssetService.UploadVideoAsync(dto.VideoFile, dto.ArabicMeaning, "dictionary_request_video", userId);

            var request = new DictionaryRequest
            {
                Id = Guid.NewGuid(),
                ArabicMeaning = dto.ArabicMeaning,
                NormalizedArabicMeaning = dto.ArabicMeaning.ToLower(),
                Notes = dto.Notes,
                VideoFileAssetId = fileAsset.Id,
                SubmittedByUserId = userId,
                Status = "pending",
                CreatedAt = DateTime.UtcNow,
                UpdatedAt = DateTime.UtcNow
            };

            _context.DictionaryRequests.Add(request);

            try
            {
                await _context.SaveChangesAsync();
            }
            catch (DbUpdateException ex)
            {
                var innerMessage = ex.InnerException?.Message;
                throw new Exception($"Database error: {innerMessage ?? ex.Message}");
            }

        
            await NotifyAdminsAboutNewRequestAsync(request, user.FullName);

            return MapToDto(request, fileAsset.StorageKey);
        }

        public async Task<List<WordRequestResponseDto>> GetMyRequestsAsync(Guid userId)
        {
            var requests = await _context.DictionaryRequests
                .Include(r => r.VideoFileAsset)
                .Where(r => r.SubmittedByUserId == userId)
                .OrderByDescending(r => r.CreatedAt)
                .ToListAsync();

            return requests.Select(r => MapToDto(r, r.VideoFileAsset?.StorageKey)).ToList();
        }

        public async Task<List<WordRequestResponseDto>> GetAllRequestsAsync(bool includePending = true, bool includeApproved = false, bool includeRejected = false)
        {
            var query = _context.DictionaryRequests
                .Include(r => r.VideoFileAsset)
                .Include(r => r.SubmittedByUser)
                .AsQueryable();

            var statuses = new List<string>();
            if (includePending) statuses.Add("pending");
            if (includeApproved) statuses.Add("approved");
            if (includeRejected) statuses.Add("rejected");

            if (statuses.Any())
                query = query.Where(r => statuses.Contains(r.Status));

            var requests = await query
                .OrderByDescending(r => r.CreatedAt)
                .ToListAsync();

            return requests.Select(r => MapToDto(r, r.VideoFileAsset?.StorageKey)).ToList();
        }

        public async Task<Guid> ApproveRequestAsync(Guid requestId, Guid adminUserId, string? adminComment, string? gloss, string? description, Guid? categoryId)
        {
            var request = await _context.DictionaryRequests
                .Include(r => r.SubmittedByUser)
                .FirstOrDefaultAsync(r => r.Id == requestId);

            if (request == null)
                throw new Exception("Request not found.");

            if (request.Status != "pending")
                throw new Exception("Request already processed.");

            var finalGloss = !string.IsNullOrWhiteSpace(gloss) ? gloss : request.ArabicMeaning;

            var normalizedMeaning = request.NormalizedArabicMeaning;
            if (normalizedMeaning.Length > 255)
                normalizedMeaning = normalizedMeaning.Substring(0, 255);

            if (categoryId.HasValue)
            {
                var categoryExists = await _context.Categories.AnyAsync(c => c.Id == categoryId.Value && c.IsActive == true);
                if (!categoryExists)
                    throw new Exception("Selected category does not exist or is inactive.");
            }

            var newWord = new DictionaryItem
            {
                Id = Guid.NewGuid(),
                ArabicMeaning = request.ArabicMeaning,
                NormalizedArabicMeaning = normalizedMeaning,
                Gloss = finalGloss,
                Description = description,
                SignVideoAssetId = request.VideoFileAssetId,
                CreatedByUserId = adminUserId,
                SourceRequestId = request.Id,
                CategoryId = categoryId,
                IsActive = true,
                CreatedAt = DateTime.UtcNow,
                UpdatedAt = DateTime.UtcNow
            };

            _context.DictionaryItems.Add(newWord);

            request.Status = "approved";
            request.ReviewedByUserId = adminUserId;
            request.AdminComment = adminComment;
            request.ReviewedAt = DateTime.UtcNow;
            request.UpdatedAt = DateTime.UtcNow;

            await _context.SaveChangesAsync();

        
            await _notificationService.CreateAsync(new CreateNotificationDto
            {
                UserId = request.SubmittedByUserId,
                Type = "word_request_approved",
                Title = "Request Approved",
                Body = $"Your request for word '{request.ArabicMeaning}' has been approved and added to the dictionary!",
                RelatedEntityType = "DictionaryItem",
                RelatedEntityId = newWord.Id
            });

            return newWord.Id;
        }

        public async Task RejectRequestAsync(Guid requestId, Guid adminUserId, string adminComment)
        {
            var request = await _context.DictionaryRequests
                .Include(r => r.SubmittedByUser)
                .FirstOrDefaultAsync(r => r.Id == requestId);

            if (request == null)
                throw new Exception("Request not found.");

            if (request.Status != "pending")
                throw new Exception("Request already processed.");

            if (string.IsNullOrWhiteSpace(adminComment))
                throw new Exception("Admin comment is required for rejection.");

            request.Status = "rejected";
            request.ReviewedByUserId = adminUserId;
            request.AdminComment = adminComment;
            request.ReviewedAt = DateTime.UtcNow;
            request.UpdatedAt = DateTime.UtcNow;

            await _context.SaveChangesAsync();

            
            await _notificationService.CreateAsync(new CreateNotificationDto
            {
                UserId = request.SubmittedByUserId,
                Type = "word_request_rejected",
                Title = "Request Rejected",
                Body = $"Your request for word '{request.ArabicMeaning}' has been rejected. Reason: {adminComment}",
                RelatedEntityType = "WordRequest",
                RelatedEntityId = request.Id
            });
        }

        private static WordRequestResponseDto MapToDto(DictionaryRequest request, string? videoUrl)
        {
            return new WordRequestResponseDto
            {
                Id = request.Id,
                ArabicMeaning = request.ArabicMeaning,
                VideoUrl = videoUrl,
                Notes = request.Notes,
                Status = request.Status,
                AdminComment = request.AdminComment,
                CreatedAt = request.CreatedAt
            };
        }

        
        private async Task NotifyAdminsAboutNewRequestAsync(DictionaryRequest request, string userName)
        {
            var admins = await _context.Users
                .Where(u => u.Role == "admin" && u.AccountStatus == "active")
                .Select(u => u.Id)
                .ToListAsync();

            if (!admins.Any()) return;

            var notifications = admins.Select(adminId => new CreateNotificationDto
            {
                UserId = adminId,
                Type = "word_request_submitted",
                Title = "New Word Request",
                Body = $"User '{userName}' requested to add word '{request.ArabicMeaning}'. Please review.",
                RelatedEntityType = "WordRequest",
                RelatedEntityId = request.Id
            }).ToList();

            await _notificationService.CreateBulkAsync(notifications);
        }
    }
}
