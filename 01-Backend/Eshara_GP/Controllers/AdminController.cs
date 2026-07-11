using Microsoft.AspNetCore.Authorization;
using Microsoft.AspNetCore.Mvc;
using Eshara_GP.DTOs.Category;
using Eshara_GP.DTOs.Dictionary;
using Eshara_GP.DTOs.WordRequest;
using Eshara_GP.Services.Interfaces;

namespace Eshara_GP.Controllers
{
    [ApiController]
    [Route("api/admin")]
    [Authorize(Roles = "admin")]
    public class AdminController : ControllerBase
    {
        private readonly IWordService _wordService;
        private readonly ICategoryService _categoryService;
        private readonly IWordRequestService _wordRequestService;

        public AdminController(IWordService wordService, ICategoryService categoryService, IWordRequestService wordRequestService)
        {
            _wordService = wordService;
            _categoryService = categoryService;
            _wordRequestService = wordRequestService;
        }

        private Guid GetUserIdFromToken()
        {
            var userIdClaim = User.FindFirst(System.Security.Claims.ClaimTypes.NameIdentifier)?.Value;
            if (string.IsNullOrEmpty(userIdClaim))
                throw new Exception("Invalid token.");
            return Guid.Parse(userIdClaim);
        }

        // ==================== WORD MANAGEMENT ====================

        [HttpPost("add-word")]
        public async Task<IActionResult> AddWord([FromForm] AddDictionaryItemDto dto)
        {
            try
            {
                var adminUserId = GetUserIdFromToken();
                var word = await _wordService.AddWordAsync(dto, adminUserId);
                return Ok(new { success = true, data = word });
            }
            catch (Exception ex)
            {
                return BadRequest(new { success = false, message = ex.Message });
            }
        }

        [HttpGet("get-all-words")]
        public async Task<IActionResult> GetAllWords([FromQuery] bool includeInactive = false, [FromQuery] Guid? categoryId = null)
        {
            try
            {
                var words = await _wordService.GetAllWordsAsync(includeInactive, categoryId);
                return Ok(words);
            }
            catch (Exception ex)
            {
                return BadRequest(new { success = false, message = ex.Message });
            }
        }

        [HttpGet("get-word-by-id/{id}")]
        public async Task<IActionResult> GetWordById(Guid id)
        {
            try
            {
                var word = await _wordService.GetWordByIdAsync(id);
                if (word == null)
                    return NotFound(new { success = false, message = "Word not found." });
                return Ok(word);
            }
            catch (Exception ex)
            {
                return BadRequest(new { success = false, message = ex.Message });
            }
        }

        [HttpPut("update-word/{id}")]
        public async Task<IActionResult> UpdateWord(Guid id, [FromBody] UpdateDictionaryItemDto dto)
        {
            try
            {
                var word = await _wordService.UpdateWordAsync(id, dto);
                return Ok(new { success = true, data = word });
            }
            catch (Exception ex)
            {
                return BadRequest(new { success = false, message = ex.Message });
            }
        }

        [HttpDelete("delete-word/{id}")]
        public async Task<IActionResult> DeleteWord(Guid id)
        {
            try
            {
                await _wordService.DeleteWordAsync(id);
                return Ok(new { success = true, message = "Word deleted successfully." });
            }
            catch (Exception ex)
            {
                return BadRequest(new { success = false, message = ex.Message });
            }
        }

        // ==================== CATEGORY MANAGEMENT ====================

        [HttpPost("categories")]
        public async Task<IActionResult> AddCategory([FromBody] AddCategoryDto dto)
        {
            try
            {
                var category = await _categoryService.AddCategoryAsync(dto);
                return Ok(new { success = true, data = category });
            }
            catch (Exception ex)
            {
                return BadRequest(new { success = false, message = ex.Message });
            }
        }

        [HttpPut("categories/{id}")]
        public async Task<IActionResult> UpdateCategory(Guid id, [FromBody] UpdateCategoryDto dto)
        {
            try
            {
                var category = await _categoryService.UpdateCategoryAsync(id, dto);
                return Ok(new { success = true, data = category });
            }
            catch (Exception ex)
            {
                return BadRequest(new { success = false, message = ex.Message });
            }
        }

        [HttpDelete("categories/{id}")]
        public async Task<IActionResult> DeleteCategory(Guid id)
        {
            try
            {
                await _categoryService.DeleteCategoryAsync(id);
                return Ok(new { success = true, message = "Category deleted successfully." });
            }
            catch (Exception ex)
            {
                return BadRequest(new { success = false, message = ex.Message });
            }
        }

        // ==================== WORD REQUESTS MANAGEMENT ====================

        [HttpGet("word-requests")]
        public async Task<IActionResult> GetAllRequests([FromQuery] bool includePending = true, [FromQuery] bool includeApproved = false, [FromQuery] bool includeRejected = false)
        {
            try
            {
                var requests = await _wordRequestService.GetAllRequestsAsync(includePending, includeApproved, includeRejected);
                return Ok(requests);
            }
            catch (Exception ex)
            {
                return BadRequest(new { success = false, message = ex.Message });
            }
        }

        [HttpPut("word-requests/{id}/approve")]
        public async Task<IActionResult> ApproveRequest(Guid id, [FromBody] ApproveRejectRequestDto dto)
        {
            var adminUserId = GetUserIdFromToken();
            var wordId = await _wordRequestService.ApproveRequestAsync(id, adminUserId, dto.AdminComment, dto.Gloss, dto.Description, dto.CategoryId);
            return Ok(new { success = true, wordId });
        }

        [HttpPut("word-requests/{id}/reject")]
        public async Task<IActionResult> RejectRequest(Guid id, [FromBody] ApproveRejectRequestDto dto)
        {
            try
            {
                if (string.IsNullOrWhiteSpace(dto.AdminComment))
                    return BadRequest(new { success = false, message = "Admin comment is required for rejection." });

                var adminUserId = GetUserIdFromToken();
                await _wordRequestService.RejectRequestAsync(id, adminUserId, dto.AdminComment);
                return Ok(new { success = true, message = "Request rejected successfully." });
            }
            catch (Exception ex)
            {
                return BadRequest(new { success = false, message = ex.Message });
            }
        }
    }
}