using Eshara_GP.DTOs.WordRequest;
using Eshara_GP.Models;

namespace Eshara_GP.Services.Interfaces
{
    public interface IWordRequestService
    {
        Task<WordRequestResponseDto> AddRequestAsync(AddWordRequestDto dto, Guid userId);
        Task<List<WordRequestResponseDto>> GetMyRequestsAsync(Guid userId);
        Task<List<WordRequestResponseDto>> GetAllRequestsAsync(bool includePending = true, bool includeApproved = false, bool includeRejected = false);
        Task<Guid> ApproveRequestAsync(Guid requestId, Guid adminUserId, string? adminComment, string? gloss, string? description, Guid? categoryId);
        Task RejectRequestAsync(Guid requestId, Guid adminUserId, string adminComment);
    }
}