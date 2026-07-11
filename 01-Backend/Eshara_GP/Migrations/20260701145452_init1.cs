using System;
using Microsoft.EntityFrameworkCore.Migrations;

#nullable disable

namespace Eshara_GP.Migrations
{
    /// <inheritdoc />
    public partial class init1 : Migration
    {
        /// <inheritdoc />
        protected override void Up(MigrationBuilder migrationBuilder)
        {
            migrationBuilder.CreateTable(
                name: "categories",
                columns: table => new
                {
                    id = table.Column<Guid>(type: "uniqueidentifier", nullable: false, defaultValueSql: "(newid())"),
                    name = table.Column<string>(type: "nvarchar(100)", maxLength: 100, nullable: false),
                    description = table.Column<string>(type: "nvarchar(max)", nullable: true),
                    is_active = table.Column<bool>(type: "bit", nullable: false, defaultValue: true),
                    created_at = table.Column<DateTime>(type: "datetime2", nullable: false, defaultValueSql: "(getutcdate())"),
                    updated_at = table.Column<DateTime>(type: "datetime2", nullable: false, defaultValueSql: "(getutcdate())"),
                    deleted_at = table.Column<DateTime>(type: "datetime2", nullable: true)
                },
                constraints: table =>
                {
                    table.PrimaryKey("PK_categories", x => x.id);
                });

            migrationBuilder.CreateTable(
                name: "job_events",
                columns: table => new
                {
                    id = table.Column<Guid>(type: "uniqueidentifier", nullable: false, defaultValueSql: "(newid())"),
                    job_id = table.Column<Guid>(type: "uniqueidentifier", nullable: false),
                    event_type = table.Column<string>(type: "nvarchar(50)", maxLength: 50, nullable: false),
                    status_from = table.Column<string>(type: "nvarchar(50)", maxLength: 50, nullable: true),
                    status_to = table.Column<string>(type: "nvarchar(50)", maxLength: 50, nullable: true),
                    stage = table.Column<string>(type: "nvarchar(100)", maxLength: 100, nullable: true),
                    message = table.Column<string>(type: "nvarchar(max)", nullable: true),
                    metadata_json = table.Column<string>(type: "nvarchar(max)", nullable: true),
                    created_at = table.Column<DateTime>(type: "datetime2", nullable: false, defaultValueSql: "(getutcdate())")
                },
                constraints: table =>
                {
                    table.PrimaryKey("PK_job_events", x => x.id);
                });

            migrationBuilder.CreateTable(
                name: "users",
                columns: table => new
                {
                    id = table.Column<Guid>(type: "uniqueidentifier", nullable: false, defaultValueSql: "(newid())"),
                    full_name = table.Column<string>(type: "nvarchar(150)", maxLength: 150, nullable: false),
                    email = table.Column<string>(type: "nvarchar(255)", maxLength: 255, nullable: false),
                    password_hash = table.Column<string>(type: "nvarchar(500)", maxLength: 500, nullable: false),
                    role = table.Column<string>(type: "nvarchar(30)", maxLength: 30, nullable: false, defaultValue: "regular_user"),
                    account_status = table.Column<string>(type: "nvarchar(30)", maxLength: 30, nullable: false, defaultValue: "active"),
                    last_login_at = table.Column<DateTime>(type: "datetime2", nullable: true),
                    created_at = table.Column<DateTime>(type: "datetime2", nullable: false, defaultValueSql: "(getutcdate())"),
                    updated_at = table.Column<DateTime>(type: "datetime2", nullable: false, defaultValueSql: "(getutcdate())"),
                    deleted_at = table.Column<DateTime>(type: "datetime2", nullable: true),
                    IsEmailVerified = table.Column<bool>(type: "bit", nullable: false),
                    EmailVerificationToken = table.Column<string>(type: "nvarchar(max)", nullable: true),
                    password_reset_token = table.Column<string>(type: "nvarchar(500)", maxLength: 500, nullable: true),
                    password_reset_token_expires_at = table.Column<DateTime>(type: "datetime2", nullable: true)
                },
                constraints: table =>
                {
                    table.PrimaryKey("PK_users", x => x.id);
                });

            migrationBuilder.CreateTable(
                name: "audit_logs",
                columns: table => new
                {
                    id = table.Column<Guid>(type: "uniqueidentifier", nullable: false, defaultValueSql: "(newid())"),
                    actor_user_id = table.Column<Guid>(type: "uniqueidentifier", nullable: true),
                    action = table.Column<string>(type: "nvarchar(100)", maxLength: 100, nullable: false),
                    entity_type = table.Column<string>(type: "nvarchar(100)", maxLength: 100, nullable: false),
                    entity_id = table.Column<Guid>(type: "uniqueidentifier", nullable: true),
                    metadata_json = table.Column<string>(type: "nvarchar(max)", nullable: true),
                    ip_address = table.Column<string>(type: "nvarchar(45)", maxLength: 45, nullable: true),
                    user_agent = table.Column<string>(type: "nvarchar(max)", nullable: true),
                    created_at = table.Column<DateTime>(type: "datetime2", nullable: false, defaultValueSql: "(getutcdate())")
                },
                constraints: table =>
                {
                    table.PrimaryKey("PK_audit_logs", x => x.id);
                    table.ForeignKey(
                        name: "FK_audit_logs_users_actor_user_id",
                        column: x => x.actor_user_id,
                        principalTable: "users",
                        principalColumn: "id");
                });

            migrationBuilder.CreateTable(
                name: "file_assets",
                columns: table => new
                {
                    id = table.Column<Guid>(type: "uniqueidentifier", nullable: false, defaultValueSql: "(newid())"),
                    owner_user_id = table.Column<Guid>(type: "uniqueidentifier", nullable: true),
                    file_role = table.Column<string>(type: "nvarchar(50)", maxLength: 50, nullable: false),
                    storage_provider = table.Column<string>(type: "nvarchar(50)", maxLength: 50, nullable: false, defaultValue: "local"),
                    bucket_name = table.Column<string>(type: "nvarchar(255)", maxLength: 255, nullable: true),
                    storage_key = table.Column<string>(type: "nvarchar(1000)", maxLength: 1000, nullable: false),
                    original_file_name = table.Column<string>(type: "nvarchar(255)", maxLength: 255, nullable: true),
                    mime_type = table.Column<string>(type: "nvarchar(150)", maxLength: 150, nullable: false),
                    file_extension = table.Column<string>(type: "nvarchar(20)", maxLength: 20, nullable: false),
                    file_size_bytes = table.Column<long>(type: "bigint", nullable: false),
                    duration_seconds = table.Column<int>(type: "int", nullable: true),
                    checksum_sha256 = table.Column<string>(type: "nvarchar(64)", maxLength: 64, nullable: true),
                    file_status = table.Column<string>(type: "nvarchar(40)", maxLength: 40, nullable: false, defaultValue: "uploaded"),
                    is_temporary = table.Column<bool>(type: "bit", nullable: false),
                    expires_at = table.Column<DateTime>(type: "datetime2", nullable: true),
                    deleted_at = table.Column<DateTime>(type: "datetime2", nullable: true),
                    created_at = table.Column<DateTime>(type: "datetime2", nullable: false, defaultValueSql: "(getutcdate())"),
                    updated_at = table.Column<DateTime>(type: "datetime2", nullable: false, defaultValueSql: "(getutcdate())")
                },
                constraints: table =>
                {
                    table.PrimaryKey("PK_file_assets", x => x.id);
                    table.ForeignKey(
                        name: "FK_file_assets_users_owner_user_id",
                        column: x => x.owner_user_id,
                        principalTable: "users",
                        principalColumn: "id");
                });

            migrationBuilder.CreateTable(
                name: "notifications",
                columns: table => new
                {
                    id = table.Column<Guid>(type: "uniqueidentifier", nullable: false, defaultValueSql: "(newid())"),
                    user_id = table.Column<Guid>(type: "uniqueidentifier", nullable: false),
                    notification_type = table.Column<string>(type: "nvarchar(60)", maxLength: 60, nullable: false),
                    title = table.Column<string>(type: "nvarchar(200)", maxLength: 200, nullable: false),
                    body = table.Column<string>(type: "nvarchar(max)", nullable: false),
                    related_entity_type = table.Column<string>(type: "nvarchar(60)", maxLength: 60, nullable: true),
                    related_entity_id = table.Column<Guid>(type: "uniqueidentifier", nullable: true),
                    is_read = table.Column<bool>(type: "bit", nullable: false),
                    read_at = table.Column<DateTime>(type: "datetime2", nullable: true),
                    created_at = table.Column<DateTime>(type: "datetime2", nullable: false, defaultValueSql: "(getutcdate())"),
                    deleted_at = table.Column<DateTime>(type: "datetime2", nullable: true)
                },
                constraints: table =>
                {
                    table.PrimaryKey("PK_notifications", x => x.id);
                    table.ForeignKey(
                        name: "FK_notifications_users_user_id",
                        column: x => x.user_id,
                        principalTable: "users",
                        principalColumn: "id");
                });

            migrationBuilder.CreateTable(
                name: "refresh_tokens",
                columns: table => new
                {
                    id = table.Column<Guid>(type: "uniqueidentifier", nullable: false, defaultValueSql: "(newid())"),
                    user_id = table.Column<Guid>(type: "uniqueidentifier", nullable: false),
                    token_hash = table.Column<string>(type: "nvarchar(500)", maxLength: 500, nullable: false),
                    expires_at = table.Column<DateTime>(type: "datetime2", nullable: false),
                    revoked_at = table.Column<DateTime>(type: "datetime2", nullable: true),
                    created_at = table.Column<DateTime>(type: "datetime2", nullable: false, defaultValueSql: "(getutcdate())")
                },
                constraints: table =>
                {
                    table.PrimaryKey("PK_refresh_tokens", x => x.id);
                    table.ForeignKey(
                        name: "FK_refresh_tokens_users_user_id",
                        column: x => x.user_id,
                        principalTable: "users",
                        principalColumn: "id");
                });

            migrationBuilder.CreateTable(
                name: "user_notification_preferences",
                columns: table => new
                {
                    id = table.Column<Guid>(type: "uniqueidentifier", nullable: false, defaultValueSql: "(newid())"),
                    user_id = table.Column<Guid>(type: "uniqueidentifier", nullable: false),
                    dictionary_updates_enabled = table.Column<bool>(type: "bit", nullable: false, defaultValue: true),
                    request_status_updates_enabled = table.Column<bool>(type: "bit", nullable: false, defaultValue: true),
                    push_notifications_enabled = table.Column<bool>(type: "bit", nullable: false),
                    created_at = table.Column<DateTime>(type: "datetime2", nullable: false, defaultValueSql: "(getutcdate())"),
                    updated_at = table.Column<DateTime>(type: "datetime2", nullable: false, defaultValueSql: "(getutcdate())")
                },
                constraints: table =>
                {
                    table.PrimaryKey("PK_user_notification_preferences", x => x.id);
                    table.ForeignKey(
                        name: "FK_user_notification_preferences_users_user_id",
                        column: x => x.user_id,
                        principalTable: "users",
                        principalColumn: "id");
                });

            migrationBuilder.CreateTable(
                name: "dictionary_requests",
                columns: table => new
                {
                    id = table.Column<Guid>(type: "uniqueidentifier", nullable: false, defaultValueSql: "(newid())"),
                    submitted_by_user_id = table.Column<Guid>(type: "uniqueidentifier", nullable: false),
                    video_file_asset_id = table.Column<Guid>(type: "uniqueidentifier", nullable: false),
                    arabic_meaning = table.Column<string>(type: "nvarchar(255)", maxLength: 255, nullable: false),
                    normalized_arabic_meaning = table.Column<string>(type: "nvarchar(255)", maxLength: 255, nullable: false),
                    notes = table.Column<string>(type: "nvarchar(max)", nullable: true),
                    status = table.Column<string>(type: "nvarchar(40)", maxLength: 40, nullable: false, defaultValue: "pending"),
                    reviewed_by_user_id = table.Column<Guid>(type: "uniqueidentifier", nullable: true),
                    admin_comment = table.Column<string>(type: "nvarchar(max)", nullable: true),
                    reviewed_at = table.Column<DateTime>(type: "datetime2", nullable: true),
                    created_at = table.Column<DateTime>(type: "datetime2", nullable: false, defaultValueSql: "(getutcdate())"),
                    updated_at = table.Column<DateTime>(type: "datetime2", nullable: false, defaultValueSql: "(getutcdate())"),
                    deleted_at = table.Column<DateTime>(type: "datetime2", nullable: true),
                    CategoryId = table.Column<Guid>(type: "uniqueidentifier", nullable: true)
                },
                constraints: table =>
                {
                    table.PrimaryKey("PK_dictionary_requests", x => x.id);
                    table.ForeignKey(
                        name: "FK_dictionary_requests_categories_CategoryId",
                        column: x => x.CategoryId,
                        principalTable: "categories",
                        principalColumn: "id");
                    table.ForeignKey(
                        name: "FK_dictionary_requests_file_assets_video_file_asset_id",
                        column: x => x.video_file_asset_id,
                        principalTable: "file_assets",
                        principalColumn: "id");
                    table.ForeignKey(
                        name: "FK_dictionary_requests_users_reviewed_by_user_id",
                        column: x => x.reviewed_by_user_id,
                        principalTable: "users",
                        principalColumn: "id");
                    table.ForeignKey(
                        name: "FK_dictionary_requests_users_submitted_by_user_id",
                        column: x => x.submitted_by_user_id,
                        principalTable: "users",
                        principalColumn: "id");
                });

            migrationBuilder.CreateTable(
                name: "processing_jobs",
                columns: table => new
                {
                    id = table.Column<Guid>(type: "uniqueidentifier", nullable: false, defaultValueSql: "(newid())"),
                    user_id = table.Column<Guid>(type: "uniqueidentifier", nullable: false),
                    conversion_direction = table.Column<string>(type: "nvarchar(40)", maxLength: 40, nullable: false),
                    input_type = table.Column<string>(type: "nvarchar(50)", maxLength: 50, nullable: false),
                    input_text = table.Column<string>(type: "nvarchar(max)", nullable: true),
                    input_file_asset_id = table.Column<Guid>(type: "uniqueidentifier", nullable: true),
                    status = table.Column<string>(type: "nvarchar(50)", maxLength: 50, nullable: false, defaultValue: "created"),
                    current_stage = table.Column<string>(type: "nvarchar(100)", maxLength: 100, nullable: true),
                    attempt_count = table.Column<int>(type: "int", nullable: false),
                    queued_at = table.Column<DateTime>(type: "datetime2", nullable: true),
                    started_at = table.Column<DateTime>(type: "datetime2", nullable: true),
                    completed_at = table.Column<DateTime>(type: "datetime2", nullable: true),
                    failed_at = table.Column<DateTime>(type: "datetime2", nullable: true),
                    error_code = table.Column<string>(type: "nvarchar(100)", maxLength: 100, nullable: true),
                    user_error_message = table.Column<string>(type: "nvarchar(max)", nullable: true),
                    technical_error_details = table.Column<string>(type: "nvarchar(max)", nullable: true),
                    created_at = table.Column<DateTime>(type: "datetime2", nullable: false, defaultValueSql: "(getutcdate())"),
                    updated_at = table.Column<DateTime>(type: "datetime2", nullable: false, defaultValueSql: "(getutcdate())"),
                    deleted_at = table.Column<DateTime>(type: "datetime2", nullable: true)
                },
                constraints: table =>
                {
                    table.PrimaryKey("PK_processing_jobs", x => x.id);
                    table.ForeignKey(
                        name: "FK_processing_jobs_file_assets_input_file_asset_id",
                        column: x => x.input_file_asset_id,
                        principalTable: "file_assets",
                        principalColumn: "id");
                    table.ForeignKey(
                        name: "FK_processing_jobs_users_user_id",
                        column: x => x.user_id,
                        principalTable: "users",
                        principalColumn: "id");
                });

            migrationBuilder.CreateTable(
                name: "dictionary_items",
                columns: table => new
                {
                    id = table.Column<Guid>(type: "uniqueidentifier", nullable: false, defaultValueSql: "(newid())"),
                    source_request_id = table.Column<Guid>(type: "uniqueidentifier", nullable: true),
                    sign_video_asset_id = table.Column<Guid>(type: "uniqueidentifier", nullable: false),
                    created_by_user_id = table.Column<Guid>(type: "uniqueidentifier", nullable: true),
                    approved_by_user_id = table.Column<Guid>(type: "uniqueidentifier", nullable: true),
                    arabic_meaning = table.Column<string>(type: "nvarchar(255)", maxLength: 255, nullable: false),
                    normalized_arabic_meaning = table.Column<string>(type: "nvarchar(255)", maxLength: 255, nullable: false),
                    gloss = table.Column<string>(type: "nvarchar(255)", maxLength: 255, nullable: false),
                    avatar_motion_id = table.Column<string>(type: "nvarchar(255)", maxLength: 255, nullable: true),
                    language_variant = table.Column<string>(type: "nvarchar(100)", maxLength: 100, nullable: false, defaultValue: "EGSL-like"),
                    description = table.Column<string>(type: "nvarchar(max)", nullable: true),
                    is_active = table.Column<bool>(type: "bit", nullable: false, defaultValue: true),
                    created_at = table.Column<DateTime>(type: "datetime2", nullable: false, defaultValueSql: "(getutcdate())"),
                    updated_at = table.Column<DateTime>(type: "datetime2", nullable: false, defaultValueSql: "(getutcdate())"),
                    deleted_at = table.Column<DateTime>(type: "datetime2", nullable: true),
                    CategoryId = table.Column<Guid>(type: "uniqueidentifier", nullable: true)
                },
                constraints: table =>
                {
                    table.PrimaryKey("PK_dictionary_items", x => x.id);
                    table.ForeignKey(
                        name: "FK_dictionary_items_categories_CategoryId",
                        column: x => x.CategoryId,
                        principalTable: "categories",
                        principalColumn: "id");
                    table.ForeignKey(
                        name: "FK_dictionary_items_dictionary_requests_source_request_id",
                        column: x => x.source_request_id,
                        principalTable: "dictionary_requests",
                        principalColumn: "id");
                    table.ForeignKey(
                        name: "FK_dictionary_items_file_assets_sign_video_asset_id",
                        column: x => x.sign_video_asset_id,
                        principalTable: "file_assets",
                        principalColumn: "id");
                    table.ForeignKey(
                        name: "FK_dictionary_items_users_approved_by_user_id",
                        column: x => x.approved_by_user_id,
                        principalTable: "users",
                        principalColumn: "id");
                    table.ForeignKey(
                        name: "FK_dictionary_items_users_created_by_user_id",
                        column: x => x.created_by_user_id,
                        principalTable: "users",
                        principalColumn: "id");
                });

            migrationBuilder.CreateTable(
                name: "results",
                columns: table => new
                {
                    id = table.Column<Guid>(type: "uniqueidentifier", nullable: false, defaultValueSql: "(newid())"),
                    job_id = table.Column<Guid>(type: "uniqueidentifier", nullable: false),
                    user_id = table.Column<Guid>(type: "uniqueidentifier", nullable: false),
                    result_type = table.Column<string>(type: "nvarchar(50)", maxLength: 50, nullable: false),
                    result_text = table.Column<string>(type: "nvarchar(max)", nullable: true),
                    result_file_asset_id = table.Column<Guid>(type: "uniqueidentifier", nullable: true),
                    model_version = table.Column<string>(type: "nvarchar(100)", maxLength: 100, nullable: true),
                    created_at = table.Column<DateTime>(type: "datetime2", nullable: false, defaultValueSql: "(getutcdate())"),
                    deleted_at = table.Column<DateTime>(type: "datetime2", nullable: true)
                },
                constraints: table =>
                {
                    table.PrimaryKey("PK_results", x => x.id);
                    table.ForeignKey(
                        name: "FK_results_file_assets_result_file_asset_id",
                        column: x => x.result_file_asset_id,
                        principalTable: "file_assets",
                        principalColumn: "id");
                    table.ForeignKey(
                        name: "FK_results_processing_jobs_job_id",
                        column: x => x.job_id,
                        principalTable: "processing_jobs",
                        principalColumn: "id");
                    table.ForeignKey(
                        name: "FK_results_users_user_id",
                        column: x => x.user_id,
                        principalTable: "users",
                        principalColumn: "id");
                });

            migrationBuilder.CreateTable(
                name: "sign_plans",
                columns: table => new
                {
                    id = table.Column<Guid>(type: "uniqueidentifier", nullable: false, defaultValueSql: "(newid())"),
                    job_id = table.Column<Guid>(type: "uniqueidentifier", nullable: false),
                    gloss_sequence_json = table.Column<string>(type: "nvarchar(max)", nullable: false),
                    unknown_words_json = table.Column<string>(type: "nvarchar(max)", nullable: false, defaultValue: "[]"),
                    planning_method = table.Column<string>(type: "nvarchar(100)", maxLength: 100, nullable: true),
                    model_version = table.Column<string>(type: "nvarchar(100)", maxLength: 100, nullable: true),
                    confidence = table.Column<decimal>(type: "decimal(5,4)", nullable: true),
                    created_at = table.Column<DateTime>(type: "datetime2", nullable: false, defaultValueSql: "(getutcdate())")
                },
                constraints: table =>
                {
                    table.PrimaryKey("PK_sign_plans", x => x.id);
                    table.ForeignKey(
                        name: "FK_sign_plans_processing_jobs_job_id",
                        column: x => x.job_id,
                        principalTable: "processing_jobs",
                        principalColumn: "id");
                });

            migrationBuilder.CreateTable(
                name: "sign_recognition_results",
                columns: table => new
                {
                    id = table.Column<Guid>(type: "uniqueidentifier", nullable: false, defaultValueSql: "(newid())"),
                    job_id = table.Column<Guid>(type: "uniqueidentifier", nullable: false),
                    recognized_text = table.Column<string>(type: "nvarchar(max)", nullable: false),
                    recognized_gloss_json = table.Column<string>(type: "nvarchar(max)", nullable: true),
                    confidence = table.Column<decimal>(type: "decimal(5,4)", nullable: true),
                    model_version = table.Column<string>(type: "nvarchar(100)", maxLength: 100, nullable: true),
                    raw_model_output_json = table.Column<string>(type: "nvarchar(max)", nullable: true),
                    created_at = table.Column<DateTime>(type: "datetime2", nullable: false, defaultValueSql: "(getutcdate())")
                },
                constraints: table =>
                {
                    table.PrimaryKey("PK_sign_recognition_results", x => x.id);
                    table.ForeignKey(
                        name: "FK_sign_recognition_results_processing_jobs_job_id",
                        column: x => x.job_id,
                        principalTable: "processing_jobs",
                        principalColumn: "id");
                });

            migrationBuilder.CreateTable(
                name: "text_processing_results",
                columns: table => new
                {
                    id = table.Column<Guid>(type: "uniqueidentifier", nullable: false, defaultValueSql: "(newid())"),
                    job_id = table.Column<Guid>(type: "uniqueidentifier", nullable: false),
                    raw_text = table.Column<string>(type: "nvarchar(max)", nullable: false),
                    normalized_text = table.Column<string>(type: "nvarchar(max)", nullable: false),
                    stt_confidence = table.Column<decimal>(type: "decimal(5,4)", nullable: true),
                    stt_model_version = table.Column<string>(type: "nvarchar(100)", maxLength: 100, nullable: true),
                    normalization_version = table.Column<string>(type: "nvarchar(100)", maxLength: 100, nullable: true),
                    created_at = table.Column<DateTime>(type: "datetime2", nullable: false, defaultValueSql: "(getutcdate())")
                },
                constraints: table =>
                {
                    table.PrimaryKey("PK_text_processing_results", x => x.id);
                    table.ForeignKey(
                        name: "FK_text_processing_results_processing_jobs_job_id",
                        column: x => x.job_id,
                        principalTable: "processing_jobs",
                        principalColumn: "id");
                });

            migrationBuilder.InsertData(
                table: "users",
                columns: new[] { "id", "account_status", "created_at", "deleted_at", "email", "EmailVerificationToken", "full_name", "IsEmailVerified", "last_login_at", "password_hash", "password_reset_token", "password_reset_token_expires_at", "role", "updated_at" },
                values: new object[] { new Guid("00000000-0000-0000-0000-000000000001"), "active", new DateTime(2026, 7, 1, 14, 54, 51, 965, DateTimeKind.Utc).AddTicks(3797), null, "admin@eshara.com", null, "System Admin", true, null, "$2a$11$X4EQomJ6kAPEsH0q3gdEVuwzQ5wgKkmRyLzA/MwrHoKDoZDLWwEta", null, null, "admin", new DateTime(2026, 7, 1, 14, 54, 51, 965, DateTimeKind.Utc).AddTicks(3799) });

            migrationBuilder.CreateIndex(
                name: "IX_audit_logs_actor_user_id",
                table: "audit_logs",
                column: "actor_user_id");

            migrationBuilder.CreateIndex(
                name: "ix_categories_name",
                table: "categories",
                column: "name",
                unique: true);

            migrationBuilder.CreateIndex(
                name: "IX_dictionary_items_approved_by_user_id",
                table: "dictionary_items",
                column: "approved_by_user_id");

            migrationBuilder.CreateIndex(
                name: "IX_dictionary_items_CategoryId",
                table: "dictionary_items",
                column: "CategoryId");

            migrationBuilder.CreateIndex(
                name: "IX_dictionary_items_created_by_user_id",
                table: "dictionary_items",
                column: "created_by_user_id");

            migrationBuilder.CreateIndex(
                name: "IX_dictionary_items_sign_video_asset_id",
                table: "dictionary_items",
                column: "sign_video_asset_id");

            migrationBuilder.CreateIndex(
                name: "IX_dictionary_items_source_request_id",
                table: "dictionary_items",
                column: "source_request_id");

            migrationBuilder.CreateIndex(
                name: "IX_dictionary_requests_CategoryId",
                table: "dictionary_requests",
                column: "CategoryId");

            migrationBuilder.CreateIndex(
                name: "IX_dictionary_requests_reviewed_by_user_id",
                table: "dictionary_requests",
                column: "reviewed_by_user_id");

            migrationBuilder.CreateIndex(
                name: "IX_dictionary_requests_submitted_by_user_id",
                table: "dictionary_requests",
                column: "submitted_by_user_id");

            migrationBuilder.CreateIndex(
                name: "IX_dictionary_requests_video_file_asset_id",
                table: "dictionary_requests",
                column: "video_file_asset_id");

            migrationBuilder.CreateIndex(
                name: "IX_file_assets_owner_user_id",
                table: "file_assets",
                column: "owner_user_id");

            migrationBuilder.CreateIndex(
                name: "IX_notifications_user_id",
                table: "notifications",
                column: "user_id");

            migrationBuilder.CreateIndex(
                name: "IX_processing_jobs_input_file_asset_id",
                table: "processing_jobs",
                column: "input_file_asset_id");

            migrationBuilder.CreateIndex(
                name: "IX_processing_jobs_user_id",
                table: "processing_jobs",
                column: "user_id");

            migrationBuilder.CreateIndex(
                name: "IX_refresh_tokens_user_id",
                table: "refresh_tokens",
                column: "user_id");

            migrationBuilder.CreateIndex(
                name: "IX_results_job_id",
                table: "results",
                column: "job_id");

            migrationBuilder.CreateIndex(
                name: "IX_results_result_file_asset_id",
                table: "results",
                column: "result_file_asset_id");

            migrationBuilder.CreateIndex(
                name: "IX_results_user_id",
                table: "results",
                column: "user_id");

            migrationBuilder.CreateIndex(
                name: "IX_sign_plans_job_id",
                table: "sign_plans",
                column: "job_id");

            migrationBuilder.CreateIndex(
                name: "IX_sign_recognition_results_job_id",
                table: "sign_recognition_results",
                column: "job_id");

            migrationBuilder.CreateIndex(
                name: "IX_text_processing_results_job_id",
                table: "text_processing_results",
                column: "job_id");

            migrationBuilder.CreateIndex(
                name: "IX_user_notification_preferences_user_id",
                table: "user_notification_preferences",
                column: "user_id");

            migrationBuilder.CreateIndex(
                name: "IX_users_email",
                table: "users",
                column: "email");
        }

        /// <inheritdoc />
        protected override void Down(MigrationBuilder migrationBuilder)
        {
            migrationBuilder.DropTable(
                name: "audit_logs");

            migrationBuilder.DropTable(
                name: "dictionary_items");

            migrationBuilder.DropTable(
                name: "job_events");

            migrationBuilder.DropTable(
                name: "notifications");

            migrationBuilder.DropTable(
                name: "refresh_tokens");

            migrationBuilder.DropTable(
                name: "results");

            migrationBuilder.DropTable(
                name: "sign_plans");

            migrationBuilder.DropTable(
                name: "sign_recognition_results");

            migrationBuilder.DropTable(
                name: "text_processing_results");

            migrationBuilder.DropTable(
                name: "user_notification_preferences");

            migrationBuilder.DropTable(
                name: "dictionary_requests");

            migrationBuilder.DropTable(
                name: "processing_jobs");

            migrationBuilder.DropTable(
                name: "categories");

            migrationBuilder.DropTable(
                name: "file_assets");

            migrationBuilder.DropTable(
                name: "users");
        }
    }
}
