from __future__ import annotations

from dataclasses import dataclass

from app.models.schemas import SignPlanResponse, TextToAvatarResponse
from app.services.arabic_normalizer import ArabicNormalizer
from app.services.avatar_generator import AvatarGenerator, RenderMode
from app.services.sign_planner import SignPlanner


@dataclass(frozen=True)
class TextToAvatarConversionResult:
    avatar: TextToAvatarResponse
    sign_plan: SignPlanResponse


class TextToAvatarService:
    def __init__(
        self,
        normalizer: ArabicNormalizer | None = None,
        planner: SignPlanner | None = None,
        avatar_generator: AvatarGenerator | None = None,
    ) -> None:
        self.normalizer = normalizer or ArabicNormalizer()
        self.planner = planner or SignPlanner(normalizer=self.normalizer)
        self.avatar_generator = avatar_generator or AvatarGenerator()

    def convert_text_to_avatar(
        self,
        text: str,
        job_id: str,
        render_mode: RenderMode = "real",
    ) -> TextToAvatarConversionResult:
        normalized_text = self.normalizer.normalize(text)
        plan = self.planner.plan(normalized_text)
        sign_plan = SignPlanResponse(**plan)
        missing_tokens = plan["missing_tokens"]

        if missing_tokens:
            avatar = TextToAvatarResponse(
                job_id=job_id,
                status="missing_tokens",
                original_text=text,
                normalized_text=plan["normalized_text"],
                gloss_sequence=plan["gloss_sequence"],
                missing_tokens=missing_tokens,
                avatar_output_path=None,
                missing_clips=[],
                message="Text contains tokens that are not available in the sign dictionary.",
            )
            return TextToAvatarConversionResult(avatar=avatar, sign_plan=sign_plan)

        avatar_result = self.avatar_generator.generate(plan["gloss_sequence"], job_id, render_mode=render_mode)
        avatar = TextToAvatarResponse(
            job_id=str(avatar_result["job_id"]),
            status=avatar_result["status"],
            original_text=text,
            normalized_text=plan["normalized_text"],
            gloss_sequence=plan["gloss_sequence"],
            missing_tokens=[],
            avatar_output_path=avatar_result["output_path"],
            missing_clips=avatar_result["missing_clips"],
            message=str(avatar_result["message"]),
        )
        return TextToAvatarConversionResult(avatar=avatar, sign_plan=sign_plan)
