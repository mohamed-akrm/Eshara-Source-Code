using Eshara_GP.DTOs.Category;

namespace Eshara_GP.Services.Interfaces
{
    public interface ICategoryService
    {
        Task<CategoryResponseDto> AddCategoryAsync(AddCategoryDto dto);
        Task<List<CategoryResponseDto>> GetAllCategoriesAsync(bool includeInactive = false);
        Task<CategoryResponseDto?> GetCategoryByIdAsync(Guid id);
        Task<CategoryResponseDto> UpdateCategoryAsync(Guid id, UpdateCategoryDto dto);
        Task DeleteCategoryAsync(Guid id);
    }
}