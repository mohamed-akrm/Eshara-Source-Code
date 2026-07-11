using System.Security.Claims;
using Microsoft.AspNetCore.Authorization;
using Microsoft.AspNetCore.Mvc;
using Eshara_GP.DTOs.Auth;
using Eshara_GP.DTOs.Dictionary;
using Eshara_GP.Services.Interfaces;

namespace Eshara_GP.Controllers
{
    [ApiController]
    [Route("api/[controller]")]
    [Authorize]
    public class UserController : ControllerBase
    {
        private readonly IUserService _userService;
        private readonly IWordService _wordService;

        public UserController(IUserService userService, IWordService wordService)
        {
            _userService = userService;
            _wordService = wordService;
        }

        private Guid GetUserIdFromToken()
        {
            var userIdClaim = User.FindFirst(ClaimTypes.NameIdentifier)?.Value;
            if (string.IsNullOrEmpty(userIdClaim))
                throw new Exception("Invalid token.");
            return Guid.Parse(userIdClaim);
        }

        [HttpGet("profile")]
        public async Task<IActionResult> GetProfile()
        {
            try
            {
                var userId = GetUserIdFromToken();
                var profile = await _userService.GetProfileAsync(userId);
                return Ok(profile);
            }
            catch (Exception ex)
            {
                return Unauthorized(new { success = false, message = ex.Message });
            }
        }

        [HttpPut("profile")]
        public async Task<IActionResult> UpdateProfile([FromBody] UpdateProfileDto dto)
        {
            try
            {
                var userId = GetUserIdFromToken();
                await _userService.UpdateProfileAsync(userId, dto);
                return Ok(new { success = true, message = "Profile updated successfully." });
            }
            catch (Exception ex)
            {
                return BadRequest(new { success = false, message = ex.Message });
            }
        }

        [HttpPost("change-password")]
        public async Task<IActionResult> ChangePassword([FromBody] ChangePasswordDto dto)
        {
            try
            {
                var userId = GetUserIdFromToken();
                await _userService.ChangePasswordAsync(userId, dto);
                return Ok(new { success = true, message = "Password changed successfully." });
            }
            catch (Exception ex)
            {
                return BadRequest(new { success = false, message = ex.Message });
            }
        }

        
        [HttpGet("get-all-words")]
        public async Task<IActionResult> GetAllWords([FromQuery] bool includeInactive = false)
        {
            try
            {
                var words = await _wordService.GetAllWordsAsync(includeInactive);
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

        [HttpGet("search-words")]
        public async Task<IActionResult> SearchWords([FromQuery] string text)
        {
            try
            {
                if (string.IsNullOrWhiteSpace(text))
                    return BadRequest(new { success = false, message = "Search text is required." });

                var words = await _wordService.SearchWordsAsync(text);
                return Ok(words);
            }
            catch (Exception ex)
            {
                return BadRequest(new { success = false, message = ex.Message });
            }
        }
    }
}
