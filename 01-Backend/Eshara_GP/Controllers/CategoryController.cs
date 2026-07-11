using Microsoft.AspNetCore.Authorization;
using Microsoft.AspNetCore.Mvc;
using Eshara_GP.DTOs.Category;
using Eshara_GP.Services.Interfaces;

namespace Eshara_GP.Controllers
{
    [ApiController]
    [Route("api/categories")]
    [Authorize]
    public class CategoryController : ControllerBase
    {
        private readonly ICategoryService _categoryService;
        private readonly IWordService _wordService;

        public CategoryController(ICategoryService categoryService, IWordService wordService)
        {
            _categoryService = categoryService;
            _wordService = wordService;
        }

        [HttpGet]
        public async Task<IActionResult> GetAllCategories([FromQuery] bool includeInactive = false)
        {
            try
            {
                var categories = await _categoryService.GetAllCategoriesAsync(includeInactive);
                return Ok(categories);
            }
            catch (Exception ex)
            {
                return BadRequest(new { success = false, message = ex.Message });
            }
        }

        [HttpGet("{id}")]
        public async Task<IActionResult> GetCategoryById(Guid id)
        {
            try
            {
                var category = await _categoryService.GetCategoryByIdAsync(id);
                if (category == null)
                    return NotFound(new { success = false, message = "Category not found" });

                return Ok(category);
            }
            catch (Exception ex)
            {
                return BadRequest(new { success = false, message = ex.Message });
            }
        }

        // GET: api/categories/{id}/words
        [HttpGet("{id}/words")]
        public async Task<IActionResult> GetWordsByCategory(Guid id, [FromQuery] bool includeInactive = false)
        {
            try
            {
                var category = await _categoryService.GetCategoryByIdAsync(id);
                if (category == null)
                    return NotFound(new { success = false, message = "Category not found." });

                var words = await _wordService.GetAllWordsAsync(includeInactive, id);
                return Ok(words);
            }
            catch (Exception ex)
            {
                return BadRequest(new { success = false, message = ex.Message });
            }
        }
    }
}