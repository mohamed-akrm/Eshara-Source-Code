using Eshara_GP.DTOs.Dictionary;

namespace Eshara_GP.Services.Interfaces
{
    public interface IWordService
    {
        Task<DictionaryItemResponseDto> AddWordAsync(AddDictionaryItemDto dto, Guid adminUserId);
        Task<List<DictionaryItemResponseDto>> GetAllWordsAsync(bool includeInactive = false, Guid? categoryId = null);
        Task<DictionaryItemResponseDto?> GetWordByIdAsync(Guid id);
        Task<DictionaryItemResponseDto> UpdateWordAsync(Guid id, UpdateDictionaryItemDto dto);
        Task DeleteWordAsync(Guid id);
        Task<List<DictionaryItemResponseDto>> SearchWordsAsync(string searchText);
    }
}