using Eshara_GP.DTOs.Translation;
using Eshara_GP.Services.Interfaces;
using Microsoft.AspNetCore.Authorization;
using Microsoft.AspNetCore.Mvc;

namespace Eshara_GP.Controllers
{
    [ApiController]
    [Route("api/[controller]")]
    [Authorize]
    public class TranslationController : ControllerBase
    {
        private readonly IAiService _aiService;
        private readonly IFileAssetService _fileAssetService;
        private readonly ILogger<TranslationController> _logger;

        public TranslationController(
            IAiService aiService,
            IFileAssetService fileAssetService,
            ILogger<TranslationController> logger)
        {
            _aiService = aiService;
            _fileAssetService = fileAssetService;
            _logger = logger;
        }

    
        [HttpPost("text-to-sign")]
        public async Task<IActionResult> TextToSign([FromBody] TextToSignRequest request)
        {
            try
            {
                var jobId = Guid.NewGuid().ToString();
                _logger.LogInformation($"Text-to-Sign request: {request.Text}, JobId: {jobId}");

                var result = await _aiService.TextToSignAsync(request.Text, jobId);

                if (result.status == "error")
                {
                    return BadRequest(new TranslationResponse
                    {
                        success = false,
                        message = result.error ?? "AI Service error"
                    });
                }

                if (result.status == "missing_tokens" || result.status == "missing_clips")
                {
                    return BadRequest(new TranslationResponse
                    {
                        success = false,
                        message = "Some words are not available in the dictionary",
                        jobId = jobId
                    });
                }

            
                return Ok(new TranslationResponse
                {
                    success = true,
                    message = "Video generated successfully",
                    videoUrl = result.avatar_output_path, // ← ده الـ URL بتاع الـ ngrok
                    jobId = jobId
                });
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Error in Text-to-Sign");
                return StatusCode(500, new TranslationResponse
                {
                    success = false,
                    message = $"Internal error: {ex.Message}"
                });
            }
        }

    
        [HttpPost("sign-to-text")]
        public async Task<IActionResult> SignToText([FromForm] SignToTextRequest request)
        {
            try
            {
                _logger.LogInformation("Sign-to-Text request received");

                var result = await _aiService.SignToTextAsync(request.VideoFile);

                return Ok(new TranslationResponse
                {
                    success = true,
                    text = result
                });
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Error in Sign-to-Text");
                return StatusCode(500, new TranslationResponse
                {
                    success = false,
                    message = $"Internal error: {ex.Message}"
                });
            }
        }


        [HttpGet("health")]
        public async Task<IActionResult> Health()
        {
            try
            {
                var response = await _aiService.TextToSignAsync("test", "health_check");
                return Ok(new { success = true, status = response.status });
            }
            catch (Exception ex)
            {
                return StatusCode(500, new { success = false, message = ex.Message });
            }
        }
    }
}
