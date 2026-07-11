using Microsoft.AspNetCore.Authorization;
using Microsoft.AspNetCore.Mvc;
using Eshara_GP.DTOs.WordRequest;
using Eshara_GP.Services.Interfaces;

namespace Eshara_GP.Controllers
{
    [ApiController]
    [Route("api/word-requests")]
    [Authorize]
    public class WordRequestController : ControllerBase
    {
        private readonly IWordRequestService _wordRequestService;

        public WordRequestController(IWordRequestService wordRequestService)
        {
            _wordRequestService = wordRequestService;
        }

        private Guid GetUserIdFromToken()
        {
            var userIdClaim = User.FindFirst(System.Security.Claims.ClaimTypes.NameIdentifier)?.Value;
            if (string.IsNullOrEmpty(userIdClaim))
                throw new Exception("Invalid token.");
            return Guid.Parse(userIdClaim);
        }


        [HttpGet("my-requests")]
        public async Task<IActionResult> GetMyRequests()
        {
            try
            {
                var userId = GetUserIdFromToken();
                var requests = await _wordRequestService.GetMyRequestsAsync(userId);
                return Ok(requests);
            }
            catch (Exception ex)
            {
                return BadRequest(new { success = false, message = ex.Message });
            }
        }


        [HttpPost]
        public async Task<IActionResult> AddRequest([FromForm] AddWordRequestDto dto)
        {
            try
            {
                if (!ModelState.IsValid)
                {
                    var errors = ModelState.Values.SelectMany(v => v.Errors)
                                                  .Select(e => e.ErrorMessage);
                    return BadRequest(new { success = false, message = string.Join(", ", errors) });
                }

                var userId = GetUserIdFromToken();
                var request = await _wordRequestService.AddRequestAsync(dto, userId);
                return Ok(new { success = true, data = request });
            }
            catch (Exception ex)
            {
                return BadRequest(new { success = false, message = ex.Message });
            }
        }
    }
}
