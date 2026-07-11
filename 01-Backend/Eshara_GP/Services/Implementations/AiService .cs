using System.Text;
using System.Text.Json;
using Eshara_GP.DTOs.Translation;
using Eshara_GP.Services.Interfaces;

namespace Eshara_GP.Services.Implementations
{
    public class AiService : IAiService
    {
        private readonly HttpClient _httpClient;
        private readonly ILogger<AiService> _logger;
        private readonly IConfiguration _configuration;

        public AiService(HttpClient httpClient, ILogger<AiService> logger, IConfiguration configuration)
        {
            _httpClient = httpClient;
            _logger = logger;
            _configuration = configuration;
        }

        public async Task<AvatarResponse> TextToSignAsync(string text, string jobId)
        {
            try
            {
                var request = new { job_id = jobId, text = text };
                var json = JsonSerializer.Serialize(request);
                var content = new StringContent(json, Encoding.UTF8, "application/json");

                var response = await _httpClient.PostAsync("/convert/text-to-avatar", content);

                if (!response.IsSuccessStatusCode)
                {
                    var error = await response.Content.ReadAsStringAsync();
                    _logger.LogError($"AI Service error: {error}");
                    return new AvatarResponse
                    {
                        status = "error",
                        error = $"AI Service returned {response.StatusCode}: {error}"
                    };
                }

                var result = await response.Content.ReadFromJsonAsync<AvatarResponse>();

                if (result == null)
                {
                    return new AvatarResponse { status = "error", error = "Empty response from AI Service" };
                }

            
                if (result.status == "completed" && !string.IsNullOrEmpty(result.avatar_output_path))
                {
                    // Get the base URL from configuration
                    var baseUrl = _configuration["AiService:BaseUrl"] ?? "http://localhost:8000";

                    // Get just the filename (e.g., avatar.mp4)
                    var fileName = Path.GetFileName(result.avatar_output_path);

                    // Build the full URL correctly
                    result.avatar_output_path = $"{baseUrl}/outputs/{jobId}/{fileName}";

                    _logger.LogInformation($"Generated video URL: {result.avatar_output_path}");
                }

                return result;
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Error calling AI Service");
                return new AvatarResponse
                {
                    status = "error",
                    error = $"Failed to connect to AI Service: {ex.Message}"
                };
            }
        }

        public async Task<string> SignToTextAsync(IFormFile videoFile)
        {
            try
            {
                using var stream = videoFile.OpenReadStream();
                using var content = new MultipartFormDataContent();

                var streamContent = new StreamContent(stream);
                streamContent.Headers.ContentType = new System.Net.Http.Headers.MediaTypeHeaderValue(videoFile.ContentType);
                content.Add(streamContent, "file", videoFile.FileName);

                var response = await _httpClient.PostAsync("/sign/recognize", content);

                if (!response.IsSuccessStatusCode)
                {
                    var error = await response.Content.ReadAsStringAsync();
                    _logger.LogError($"AI Service recognition error: {error}");
                    return $"Error: {error}";
                }

                var result = await response.Content.ReadFromJsonAsync<SignRecognitionResponse>();
                return result?.arabic_text ?? "Could not recognize sign";
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Error calling AI Service for sign recognition");
                return $"Error: {ex.Message}";
            }
        }

        private class SignRecognitionResponse
        {
            public string status { get; set; }
            public string recognized_gloss { get; set; }
            public string arabic_text { get; set; }
            public double confidence { get; set; }
        }
    }
}
