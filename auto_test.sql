/*
 Navicat Premium Data Transfer

 Source Server         : 43.139.104.105-auto_test
 Source Server Type    : MySQL
 Source Server Version : 80024
 Source Host           : 43.139.104.105:3306
 Source Schema         : auto_test

 Target Server Type    : MySQL
 Target Server Version : 80024
 File Encoding         : 65001

 Date: 23/05/2023 15:29:37
*/

SET NAMES utf8mb4;
SET FOREIGN_KEY_CHECKS = 0;

-- ----------------------------
-- Table structure for api_ass
-- ----------------------------
DROP TABLE IF EXISTS `api_ass`;
CREATE TABLE `api_ass`  (
  `id` bigint NOT NULL AUTO_INCREMENT,
  `name` varchar(64) CHARACTER SET utf8mb4 COLLATE utf8mb4_general_ci NOT NULL,
  `ass_type` smallint NULL DEFAULT NULL,
  `value` varchar(1048) CHARACTER SET utf8mb4 COLLATE utf8mb4_general_ci NULL DEFAULT NULL,
  `case_id` bigint NULL DEFAULT NULL,
  `team_id` bigint NULL DEFAULT NULL,
  PRIMARY KEY (`id`) USING BTREE,
  INDEX `api_ass_case_id_633c14ff_fk_api_case_id`(`case_id`) USING BTREE,
  INDEX `api_ass_team_id_f6359e34_fk_project_id`(`team_id`) USING BTREE,
  CONSTRAINT `api_ass_case_id_633c14ff_fk_api_case_id` FOREIGN KEY (`case_id`) REFERENCES `api_case` (`id`) ON DELETE RESTRICT ON UPDATE RESTRICT,
  CONSTRAINT `api_ass_team_id_f6359e34_fk_project_id` FOREIGN KEY (`team_id`) REFERENCES `project` (`id`) ON DELETE RESTRICT ON UPDATE RESTRICT
) ENGINE = InnoDB AUTO_INCREMENT = 1 CHARACTER SET = utf8mb4 COLLATE = utf8mb4_general_ci ROW_FORMAT = Dynamic;

-- ----------------------------
-- Records of api_ass
-- ----------------------------

-- ----------------------------
-- Table structure for api_case
-- ----------------------------
DROP TABLE IF EXISTS `api_case`;
CREATE TABLE `api_case`  (
  `id` bigint NOT NULL AUTO_INCREMENT,
  `name` varchar(64) CHARACTER SET utf8mb4 COLLATE utf8mb4_general_ci NOT NULL,
  `client` smallint NOT NULL,
  `method` smallint NOT NULL,
  `url` varchar(1024) CHARACTER SET utf8mb4 COLLATE utf8mb4_general_ci NOT NULL,
  `header` varchar(2048) CHARACTER SET utf8mb4 COLLATE utf8mb4_general_ci NULL DEFAULT NULL,
  `body` longtext CHARACTER SET utf8mb4 COLLATE utf8mb4_general_ci NULL,
  `body_type` smallint NULL DEFAULT NULL,
  `rely` varchar(100) CHARACTER SET utf8mb4 COLLATE utf8mb4_general_ci NULL DEFAULT NULL,
  `ass` smallint NULL DEFAULT NULL,
  `state` smallint NULL DEFAULT NULL,
  `type` smallint NOT NULL,
  `team_id` bigint NULL DEFAULT NULL,
  PRIMARY KEY (`id`) USING BTREE,
  INDEX `api_case_team_id_08fee0cc_fk_project_id`(`team_id`) USING BTREE,
  CONSTRAINT `api_case_team_id_08fee0cc_fk_project_id` FOREIGN KEY (`team_id`) REFERENCES `project` (`id`) ON DELETE RESTRICT ON UPDATE RESTRICT
) ENGINE = InnoDB AUTO_INCREMENT = 2 CHARACTER SET = utf8mb4 COLLATE = utf8mb4_general_ci ROW_FORMAT = Dynamic;

-- ----------------------------
-- Records of api_case
-- ----------------------------


-- ----------------------------
-- Table structure for api_case_group
-- ----------------------------
DROP TABLE IF EXISTS `api_case_group`;
CREATE TABLE `api_case_group`  (
  `id` bigint NOT NULL AUTO_INCREMENT,
  `name` varchar(64) CHARACTER SET utf8mb4 COLLATE utf8mb4_general_ci NOT NULL,
  `case_id` varchar(1048) CHARACTER SET utf8mb4 COLLATE utf8mb4_general_ci NULL DEFAULT NULL,
  `case_name` varchar(1048) CHARACTER SET utf8mb4 COLLATE utf8mb4_general_ci NULL DEFAULT NULL,
  `state` smallint NULL DEFAULT NULL,
  `team_id` bigint NULL DEFAULT NULL,
  `time_name_id` bigint NULL DEFAULT NULL,
  PRIMARY KEY (`id`) USING BTREE,
  INDEX `api_case_group_team_id_09f4c3c5_fk_project_id`(`team_id`) USING BTREE,
  INDEX `api_case_group_time_name_id_f3222450_fk_time_tasks_id`(`time_name_id`) USING BTREE,
  CONSTRAINT `api_case_group_team_id_09f4c3c5_fk_project_id` FOREIGN KEY (`team_id`) REFERENCES `project` (`id`) ON DELETE RESTRICT ON UPDATE RESTRICT,
  CONSTRAINT `api_case_group_time_name_id_f3222450_fk_time_tasks_id` FOREIGN KEY (`time_name_id`) REFERENCES `time_tasks` (`id`) ON DELETE RESTRICT ON UPDATE RESTRICT
) ENGINE = InnoDB AUTO_INCREMENT = 2 CHARACTER SET = utf8mb4 COLLATE = utf8mb4_general_ci ROW_FORMAT = Dynamic;

-- ----------------------------
-- Records of api_case_group
-- ----------------------------


-- ----------------------------
-- Table structure for api_public
-- ----------------------------
DROP TABLE IF EXISTS `api_public`;
CREATE TABLE `api_public`  (
  `id` bigint NOT NULL AUTO_INCREMENT,
  `end` smallint NULL DEFAULT NULL,
  `public_type` smallint NULL DEFAULT NULL,
  `name` varchar(64) CHARACTER SET utf8mb4 COLLATE utf8mb4_general_ci NOT NULL,
  `key` varchar(128) CHARACTER SET utf8mb4 COLLATE utf8mb4_general_ci NULL DEFAULT NULL,
  `value` varchar(2048) CHARACTER SET utf8mb4 COLLATE utf8mb4_general_ci NULL DEFAULT NULL,
  `state` smallint NULL DEFAULT NULL,
  `type` smallint NULL DEFAULT NULL,
  `team_id` bigint NULL DEFAULT NULL,
  PRIMARY KEY (`id`) USING BTREE,
  INDEX `api_public_team_id_63f4d2ba_fk_project_id`(`team_id`) USING BTREE,
  CONSTRAINT `api_public_team_id_63f4d2ba_fk_project_id` FOREIGN KEY (`team_id`) REFERENCES `project` (`id`) ON DELETE RESTRICT ON UPDATE RESTRICT
) ENGINE = InnoDB AUTO_INCREMENT = 4 CHARACTER SET = utf8mb4 COLLATE = utf8mb4_general_ci ROW_FORMAT = Dynamic;

-- ----------------------------
-- Records of api_public
-- ----------------------------




-- ----------------------------
-- Table structure for api_rely_on
-- ----------------------------
DROP TABLE IF EXISTS `api_rely_on`;
CREATE TABLE `api_rely_on`  (
  `id` bigint NOT NULL AUTO_INCREMENT,
  `name` varchar(64) CHARACTER SET utf8mb4 COLLATE utf8mb4_general_ci NOT NULL,
  `rely_type` smallint NULL DEFAULT NULL,
  `value` varchar(1048) CHARACTER SET utf8mb4 COLLATE utf8mb4_general_ci NULL DEFAULT NULL,
  `type` smallint NULL DEFAULT NULL,
  `case_id` bigint NULL DEFAULT NULL,
  `team_id` bigint NULL DEFAULT NULL,
  PRIMARY KEY (`id`) USING BTREE,
  INDEX `api_rely_on_case_id_d5d57748_fk_api_case_id`(`case_id`) USING BTREE,
  INDEX `api_rely_on_team_id_2292cd23_fk_project_id`(`team_id`) USING BTREE,
  CONSTRAINT `api_rely_on_case_id_d5d57748_fk_api_case_id` FOREIGN KEY (`case_id`) REFERENCES `api_case` (`id`) ON DELETE RESTRICT ON UPDATE RESTRICT,
  CONSTRAINT `api_rely_on_team_id_2292cd23_fk_project_id` FOREIGN KEY (`team_id`) REFERENCES `project` (`id`) ON DELETE RESTRICT ON UPDATE RESTRICT
) ENGINE = InnoDB AUTO_INCREMENT = 1 CHARACTER SET = utf8mb4 COLLATE = utf8mb4_general_ci ROW_FORMAT = Dynamic;

-- ----------------------------
-- Records of api_rely_on
-- ----------------------------

-- ----------------------------
-- Table structure for api_result
-- ----------------------------
DROP TABLE IF EXISTS `api_result`;
CREATE TABLE `api_result`  (
  `id` bigint NOT NULL AUTO_INCREMENT,
  `request_url` varchar(1048) CHARACTER SET utf8mb4 COLLATE utf8mb4_general_ci NULL DEFAULT NULL,
  `request_header` longtext CHARACTER SET utf8mb4 COLLATE utf8mb4_general_ci NULL,
  `request_body` longtext CHARACTER SET utf8mb4 COLLATE utf8mb4_general_ci NULL,
  `response_header` longtext CHARACTER SET utf8mb4 COLLATE utf8mb4_general_ci NULL,
  `response_body` longtext CHARACTER SET utf8mb4 COLLATE utf8mb4_general_ci NULL,
  `code` int NULL DEFAULT NULL,
  `response_time` time(6) NULL DEFAULT NULL,
  `ass_res` smallint NULL DEFAULT NULL,
  `case_id` bigint NULL DEFAULT NULL,
  `case_group_id` bigint NULL DEFAULT NULL,
  `team_id` bigint NULL DEFAULT NULL,
  `test_obj_id` bigint NULL DEFAULT NULL,
  PRIMARY KEY (`id`) USING BTREE,
  INDEX `api_result_case_id_00d5c863_fk_api_case_id`(`case_id`) USING BTREE,
  INDEX `api_result_case_group_id_ab16a135_fk_api_case_group_id`(`case_group_id`) USING BTREE,
  INDEX `api_result_team_id_01f94641_fk_project_id`(`team_id`) USING BTREE,
  INDEX `api_result_test_obj_id_bdb3d9ff_fk_test_obj_id`(`test_obj_id`) USING BTREE,
  CONSTRAINT `api_result_case_group_id_ab16a135_fk_api_case_group_id` FOREIGN KEY (`case_group_id`) REFERENCES `api_case_group` (`id`) ON DELETE RESTRICT ON UPDATE RESTRICT,
  CONSTRAINT `api_result_case_id_00d5c863_fk_api_case_id` FOREIGN KEY (`case_id`) REFERENCES `api_case` (`id`) ON DELETE RESTRICT ON UPDATE RESTRICT,
  CONSTRAINT `api_result_team_id_01f94641_fk_project_id` FOREIGN KEY (`team_id`) REFERENCES `project` (`id`) ON DELETE RESTRICT ON UPDATE RESTRICT,
  CONSTRAINT `api_result_test_obj_id_bdb3d9ff_fk_test_obj_id` FOREIGN KEY (`test_obj_id`) REFERENCES `test_obj` (`id`) ON DELETE RESTRICT ON UPDATE RESTRICT
) ENGINE = InnoDB AUTO_INCREMENT = 1 CHARACTER SET = utf8mb4 COLLATE = utf8mb4_general_ci ROW_FORMAT = Dynamic;

-- ----------------------------
-- Records of api_result
-- ----------------------------

-- ----------------------------
-- Table structure for auth_group
-- ----------------------------
DROP TABLE IF EXISTS `auth_group`;
CREATE TABLE `auth_group`  (
  `id` int NOT NULL AUTO_INCREMENT,
  `name` varchar(150) CHARACTER SET utf8mb4 COLLATE utf8mb4_general_ci NOT NULL,
  PRIMARY KEY (`id`) USING BTREE,
  UNIQUE INDEX `name`(`name`) USING BTREE
) ENGINE = InnoDB AUTO_INCREMENT = 1 CHARACTER SET = utf8mb4 COLLATE = utf8mb4_general_ci ROW_FORMAT = Dynamic;

-- ----------------------------
-- Records of auth_group
-- ----------------------------

-- ----------------------------
-- Table structure for auth_group_permissions
-- ----------------------------
DROP TABLE IF EXISTS `auth_group_permissions`;
CREATE TABLE `auth_group_permissions`  (
  `id` bigint NOT NULL AUTO_INCREMENT,
  `group_id` int NOT NULL,
  `permission_id` int NOT NULL,
  PRIMARY KEY (`id`) USING BTREE,
  UNIQUE INDEX `auth_group_permissions_group_id_permission_id_0cd325b0_uniq`(`group_id`, `permission_id`) USING BTREE,
  INDEX `auth_group_permissio_permission_id_84c5c92e_fk_auth_perm`(`permission_id`) USING BTREE,
  CONSTRAINT `auth_group_permissio_permission_id_84c5c92e_fk_auth_perm` FOREIGN KEY (`permission_id`) REFERENCES `auth_permission` (`id`) ON DELETE RESTRICT ON UPDATE RESTRICT,
  CONSTRAINT `auth_group_permissions_group_id_b120cbf9_fk_auth_group_id` FOREIGN KEY (`group_id`) REFERENCES `auth_group` (`id`) ON DELETE RESTRICT ON UPDATE RESTRICT
) ENGINE = InnoDB AUTO_INCREMENT = 1 CHARACTER SET = utf8mb4 COLLATE = utf8mb4_general_ci ROW_FORMAT = Dynamic;

-- ----------------------------
-- Records of auth_group_permissions
-- ----------------------------

-- ----------------------------
-- Table structure for auth_permission
-- ----------------------------
DROP TABLE IF EXISTS `auth_permission`;
CREATE TABLE `auth_permission`  (
  `id` int NOT NULL AUTO_INCREMENT,
  `name` varchar(255) CHARACTER SET utf8mb4 COLLATE utf8mb4_general_ci NOT NULL,
  `content_type_id` int NOT NULL,
  `codename` varchar(100) CHARACTER SET utf8mb4 COLLATE utf8mb4_general_ci NOT NULL,
  PRIMARY KEY (`id`) USING BTREE,
  UNIQUE INDEX `auth_permission_content_type_id_codename_01ab375a_uniq`(`content_type_id`, `codename`) USING BTREE,
  CONSTRAINT `auth_permission_content_type_id_2f476e4b_fk_django_co` FOREIGN KEY (`content_type_id`) REFERENCES `django_content_type` (`id`) ON DELETE RESTRICT ON UPDATE RESTRICT
) ENGINE = InnoDB AUTO_INCREMENT = 113 CHARACTER SET = utf8mb4 COLLATE = utf8mb4_general_ci ROW_FORMAT = Dynamic;

-- ----------------------------
-- Records of auth_permission
-- ----------------------------

















































































































-- ----------------------------
-- Table structure for auth_user
-- ----------------------------
DROP TABLE IF EXISTS `auth_user`;
CREATE TABLE `auth_user`  (
  `id` int NOT NULL AUTO_INCREMENT,
  `password` varchar(128) CHARACTER SET utf8mb4 COLLATE utf8mb4_general_ci NOT NULL,
  `last_login` datetime(6) NULL DEFAULT NULL,
  `is_superuser` tinyint(1) NOT NULL,
  `username` varchar(150) CHARACTER SET utf8mb4 COLLATE utf8mb4_general_ci NOT NULL,
  `first_name` varchar(150) CHARACTER SET utf8mb4 COLLATE utf8mb4_general_ci NOT NULL,
  `last_name` varchar(150) CHARACTER SET utf8mb4 COLLATE utf8mb4_general_ci NOT NULL,
  `email` varchar(254) CHARACTER SET utf8mb4 COLLATE utf8mb4_general_ci NOT NULL,
  `is_staff` tinyint(1) NOT NULL,
  `is_active` tinyint(1) NOT NULL,
  `date_joined` datetime(6) NOT NULL,
  PRIMARY KEY (`id`) USING BTREE,
  UNIQUE INDEX `username`(`username`) USING BTREE
) ENGINE = InnoDB AUTO_INCREMENT = 1 CHARACTER SET = utf8mb4 COLLATE = utf8mb4_general_ci ROW_FORMAT = Dynamic;

-- ----------------------------
-- Records of auth_user
-- ----------------------------

-- ----------------------------
-- Table structure for auth_user_groups
-- ----------------------------
DROP TABLE IF EXISTS `auth_user_groups`;
CREATE TABLE `auth_user_groups`  (
  `id` bigint NOT NULL AUTO_INCREMENT,
  `user_id` int NOT NULL,
  `group_id` int NOT NULL,
  PRIMARY KEY (`id`) USING BTREE,
  UNIQUE INDEX `auth_user_groups_user_id_group_id_94350c0c_uniq`(`user_id`, `group_id`) USING BTREE,
  INDEX `auth_user_groups_group_id_97559544_fk_auth_group_id`(`group_id`) USING BTREE,
  CONSTRAINT `auth_user_groups_group_id_97559544_fk_auth_group_id` FOREIGN KEY (`group_id`) REFERENCES `auth_group` (`id`) ON DELETE RESTRICT ON UPDATE RESTRICT,
  CONSTRAINT `auth_user_groups_user_id_6a12ed8b_fk_auth_user_id` FOREIGN KEY (`user_id`) REFERENCES `auth_user` (`id`) ON DELETE RESTRICT ON UPDATE RESTRICT
) ENGINE = InnoDB AUTO_INCREMENT = 1 CHARACTER SET = utf8mb4 COLLATE = utf8mb4_general_ci ROW_FORMAT = Dynamic;

-- ----------------------------
-- Records of auth_user_groups
-- ----------------------------

-- ----------------------------
-- Table structure for auth_user_user_permissions
-- ----------------------------
DROP TABLE IF EXISTS `auth_user_user_permissions`;
CREATE TABLE `auth_user_user_permissions`  (
  `id` bigint NOT NULL AUTO_INCREMENT,
  `user_id` int NOT NULL,
  `permission_id` int NOT NULL,
  PRIMARY KEY (`id`) USING BTREE,
  UNIQUE INDEX `auth_user_user_permissions_user_id_permission_id_14a6b632_uniq`(`user_id`, `permission_id`) USING BTREE,
  INDEX `auth_user_user_permi_permission_id_1fbb5f2c_fk_auth_perm`(`permission_id`) USING BTREE,
  CONSTRAINT `auth_user_user_permi_permission_id_1fbb5f2c_fk_auth_perm` FOREIGN KEY (`permission_id`) REFERENCES `auth_permission` (`id`) ON DELETE RESTRICT ON UPDATE RESTRICT,
  CONSTRAINT `auth_user_user_permissions_user_id_a95ead1b_fk_auth_user_id` FOREIGN KEY (`user_id`) REFERENCES `auth_user` (`id`) ON DELETE RESTRICT ON UPDATE RESTRICT
) ENGINE = InnoDB AUTO_INCREMENT = 1 CHARACTER SET = utf8mb4 COLLATE = utf8mb4_general_ci ROW_FORMAT = Dynamic;

-- ----------------------------
-- Records of auth_user_user_permissions
-- ----------------------------

-- ----------------------------
-- Table structure for data_base
-- ----------------------------
DROP TABLE IF EXISTS `data_base`;
CREATE TABLE `data_base`  (
  `id` bigint NOT NULL AUTO_INCREMENT,
  `name` varchar(64) CHARACTER SET utf8mb4 COLLATE utf8mb4_general_ci NOT NULL,
  `user` varchar(64) CHARACTER SET utf8mb4 COLLATE utf8mb4_general_ci NULL DEFAULT NULL,
  `password` varchar(64) CHARACTER SET utf8mb4 COLLATE utf8mb4_general_ci NULL DEFAULT NULL,
  `host` varchar(64) CHARACTER SET utf8mb4 COLLATE utf8mb4_general_ci NULL DEFAULT NULL,
  `post` int NULL DEFAULT NULL,
  `team_id` bigint NULL DEFAULT NULL,
  `test_obj_id` bigint NULL DEFAULT NULL,
  PRIMARY KEY (`id`) USING BTREE,
  INDEX `data_base_team_id_796ee94b_fk_project_id`(`team_id`) USING BTREE,
  INDEX `data_base_test_obj_id_c99e8b24_fk_test_obj_id`(`test_obj_id`) USING BTREE,
  CONSTRAINT `data_base_team_id_796ee94b_fk_project_id` FOREIGN KEY (`team_id`) REFERENCES `project` (`id`) ON DELETE RESTRICT ON UPDATE RESTRICT,
  CONSTRAINT `data_base_test_obj_id_c99e8b24_fk_test_obj_id` FOREIGN KEY (`test_obj_id`) REFERENCES `test_obj` (`id`) ON DELETE RESTRICT ON UPDATE RESTRICT
) ENGINE = InnoDB AUTO_INCREMENT = 10 CHARACTER SET = utf8mb4 COLLATE = utf8mb4_general_ci ROW_FORMAT = Dynamic;

-- ----------------------------
-- Records of data_base
-- ----------------------------





-- ----------------------------
-- Table structure for django_admin_log
-- ----------------------------
DROP TABLE IF EXISTS `django_admin_log`;
CREATE TABLE `django_admin_log`  (
  `id` int NOT NULL AUTO_INCREMENT,
  `action_time` datetime(6) NOT NULL,
  `object_id` longtext CHARACTER SET utf8mb4 COLLATE utf8mb4_general_ci NULL,
  `object_repr` varchar(200) CHARACTER SET utf8mb4 COLLATE utf8mb4_general_ci NOT NULL,
  `action_flag` smallint UNSIGNED NOT NULL,
  `change_message` longtext CHARACTER SET utf8mb4 COLLATE utf8mb4_general_ci NOT NULL,
  `content_type_id` int NULL DEFAULT NULL,
  `user_id` int NOT NULL,
  PRIMARY KEY (`id`) USING BTREE,
  INDEX `django_admin_log_content_type_id_c4bce8eb_fk_django_co`(`content_type_id`) USING BTREE,
  INDEX `django_admin_log_user_id_c564eba6_fk_auth_user_id`(`user_id`) USING BTREE,
  CONSTRAINT `django_admin_log_content_type_id_c4bce8eb_fk_django_co` FOREIGN KEY (`content_type_id`) REFERENCES `django_content_type` (`id`) ON DELETE RESTRICT ON UPDATE RESTRICT,
  CONSTRAINT `django_admin_log_user_id_c564eba6_fk_auth_user_id` FOREIGN KEY (`user_id`) REFERENCES `auth_user` (`id`) ON DELETE RESTRICT ON UPDATE RESTRICT
) ENGINE = InnoDB AUTO_INCREMENT = 1 CHARACTER SET = utf8mb4 COLLATE = utf8mb4_general_ci ROW_FORMAT = Dynamic;

-- ----------------------------
-- Records of django_admin_log
-- ----------------------------

-- ----------------------------
-- Table structure for django_content_type
-- ----------------------------
DROP TABLE IF EXISTS `django_content_type`;
CREATE TABLE `django_content_type`  (
  `id` int NOT NULL AUTO_INCREMENT,
  `app_label` varchar(100) CHARACTER SET utf8mb4 COLLATE utf8mb4_general_ci NOT NULL,
  `model` varchar(100) CHARACTER SET utf8mb4 COLLATE utf8mb4_general_ci NOT NULL,
  PRIMARY KEY (`id`) USING BTREE,
  UNIQUE INDEX `django_content_type_app_label_model_76bd3d3b_uniq`(`app_label`, `model`) USING BTREE
) ENGINE = InnoDB AUTO_INCREMENT = 29 CHARACTER SET = utf8mb4 COLLATE = utf8mb4_general_ci ROW_FORMAT = Dynamic;

-- ----------------------------
-- Records of django_content_type
-- ----------------------------





























-- ----------------------------
-- Table structure for django_migrations
-- ----------------------------
DROP TABLE IF EXISTS `django_migrations`;
CREATE TABLE `django_migrations`  (
  `id` bigint NOT NULL AUTO_INCREMENT,
  `app` varchar(255) CHARACTER SET utf8mb4 COLLATE utf8mb4_general_ci NOT NULL,
  `name` varchar(255) CHARACTER SET utf8mb4 COLLATE utf8mb4_general_ci NOT NULL,
  `applied` datetime(6) NOT NULL,
  PRIMARY KEY (`id`) USING BTREE
) ENGINE = InnoDB AUTO_INCREMENT = 36 CHARACTER SET = utf8mb4 COLLATE = utf8mb4_general_ci ROW_FORMAT = Dynamic;

-- ----------------------------
-- Records of django_migrations
-- ----------------------------




































-- ----------------------------
-- Table structure for django_session
-- ----------------------------
DROP TABLE IF EXISTS `django_session`;
CREATE TABLE `django_session`  (
  `session_key` varchar(40) CHARACTER SET utf8mb4 COLLATE utf8mb4_general_ci NOT NULL,
  `session_data` longtext CHARACTER SET utf8mb4 COLLATE utf8mb4_general_ci NOT NULL,
  `expire_date` datetime(6) NOT NULL,
  PRIMARY KEY (`session_key`) USING BTREE,
  INDEX `django_session_expire_date_a5c62663`(`expire_date`) USING BTREE
) ENGINE = InnoDB CHARACTER SET = utf8mb4 COLLATE = utf8mb4_general_ci ROW_FORMAT = Dynamic;

-- ----------------------------
-- Records of django_session
-- ----------------------------

-- ----------------------------
-- Table structure for notice_config
-- ----------------------------
DROP TABLE IF EXISTS `notice_config`;
CREATE TABLE `notice_config`  (
  `id` bigint NOT NULL AUTO_INCREMENT,
  `config` varchar(1028) CHARACTER SET utf8mb4 COLLATE utf8mb4_general_ci NULL DEFAULT NULL,
  `state` smallint NULL DEFAULT NULL,
  `team_id` bigint NULL DEFAULT NULL,
  `type` smallint NULL DEFAULT NULL,
  PRIMARY KEY (`id`) USING BTREE,
  INDEX `notice_config_team_id_f0600f85_fk_project_id`(`team_id`) USING BTREE,
  CONSTRAINT `notice_config_team_id_f0600f85_fk_project_id` FOREIGN KEY (`team_id`) REFERENCES `project` (`id`) ON DELETE RESTRICT ON UPDATE RESTRICT
) ENGINE = InnoDB AUTO_INCREMENT = 6 CHARACTER SET = utf8mb4 COLLATE = utf8mb4_general_ci ROW_FORMAT = Dynamic;

-- ----------------------------
-- Records of notice_config
-- ----------------------------



-- ----------------------------
-- Table structure for project
-- ----------------------------
DROP TABLE IF EXISTS `project`;
CREATE TABLE `project`  (
  `id` bigint NOT NULL AUTO_INCREMENT,
  `name` varchar(64) CHARACTER SET utf8mb4 COLLATE utf8mb4_general_ci NOT NULL,
  `status` smallint NULL DEFAULT NULL,
  PRIMARY KEY (`id`) USING BTREE
) ENGINE = InnoDB AUTO_INCREMENT = 7 CHARACTER SET = utf8mb4 COLLATE = utf8mb4_general_ci ROW_FORMAT = Dynamic;

-- ----------------------------
-- Records of project
-- ----------------------------




-- ----------------------------
-- Table structure for role
-- ----------------------------
DROP TABLE IF EXISTS `role`;
CREATE TABLE `role`  (
  `id` bigint NOT NULL AUTO_INCREMENT,
  `name` varchar(64) CHARACTER SET utf8mb4 COLLATE utf8mb4_general_ci NOT NULL,
  `description` varchar(64) CHARACTER SET utf8mb4 COLLATE utf8mb4_general_ci NULL DEFAULT NULL,
  PRIMARY KEY (`id`) USING BTREE
) ENGINE = InnoDB AUTO_INCREMENT = 7 CHARACTER SET = utf8mb4 COLLATE = utf8mb4_general_ci ROW_FORMAT = Dynamic;

-- ----------------------------
-- Records of role
-- ----------------------------






-- ----------------------------
-- Table structure for test_obj
-- ----------------------------
DROP TABLE IF EXISTS `test_obj`;
CREATE TABLE `test_obj`  (
  `id` bigint NOT NULL AUTO_INCREMENT,
  `environment` smallint NOT NULL,
  `name` varchar(64) CHARACTER SET utf8mb4 COLLATE utf8mb4_general_ci NOT NULL,
  `value` varchar(1024) CHARACTER SET utf8mb4 COLLATE utf8mb4_general_ci NOT NULL,
  `test_type` smallint NOT NULL,
  `executor_name_id` bigint NULL DEFAULT NULL,
  `team_id` bigint NULL DEFAULT NULL,
  PRIMARY KEY (`id`) USING BTREE,
  INDEX `test_obj_executor_name_id_ca9f0101`(`executor_name_id`) USING BTREE,
  INDEX `test_obj_team_id_aea8f547_fk_project_id`(`team_id`) USING BTREE,
  CONSTRAINT `test_obj_executor_name_id_ca9f0101_fk_user_id` FOREIGN KEY (`executor_name_id`) REFERENCES `user` (`id`) ON DELETE RESTRICT ON UPDATE RESTRICT,
  CONSTRAINT `test_obj_team_id_aea8f547_fk_project_id` FOREIGN KEY (`team_id`) REFERENCES `project` (`id`) ON DELETE RESTRICT ON UPDATE RESTRICT
) ENGINE = InnoDB AUTO_INCREMENT = 11 CHARACTER SET = utf8mb4 COLLATE = utf8mb4_general_ci ROW_FORMAT = Dynamic;

-- ----------------------------
-- Records of test_obj
-- ----------------------------








-- ----------------------------
-- Table structure for time_tasks
-- ----------------------------
DROP TABLE IF EXISTS `time_tasks`;
CREATE TABLE `time_tasks`  (
  `id` bigint NOT NULL AUTO_INCREMENT,
  `name` varchar(64) CHARACTER SET utf8mb4 COLLATE utf8mb4_general_ci NULL DEFAULT NULL,
  `trigger_type` varchar(64) CHARACTER SET utf8mb4 COLLATE utf8mb4_general_ci NULL DEFAULT NULL,
  `month` varchar(64) CHARACTER SET utf8mb4 COLLATE utf8mb4_general_ci NULL DEFAULT NULL,
  `day` varchar(64) CHARACTER SET utf8mb4 COLLATE utf8mb4_general_ci NULL DEFAULT NULL,
  `hour` varchar(64) CHARACTER SET utf8mb4 COLLATE utf8mb4_general_ci NULL DEFAULT NULL,
  `minute` varchar(64) CHARACTER SET utf8mb4 COLLATE utf8mb4_general_ci NULL DEFAULT NULL,
  PRIMARY KEY (`id`) USING BTREE,
  UNIQUE INDEX `name`(`name`) USING BTREE
) ENGINE = InnoDB AUTO_INCREMENT = 6 CHARACTER SET = utf8mb4 COLLATE = utf8mb4_general_ci ROW_FORMAT = Dynamic;

-- ----------------------------
-- Records of time_tasks
-- ----------------------------





-- ----------------------------
-- Table structure for ui_case
-- ----------------------------
DROP TABLE IF EXISTS `ui_case`;
CREATE TABLE `ui_case`  (
  `id` bigint NOT NULL AUTO_INCREMENT,
  `name` varchar(64) CHARACTER SET utf8mb4 COLLATE utf8mb4_general_ci NOT NULL,
  `run_flow` varchar(2000) CHARACTER SET utf8mb4 COLLATE utf8mb4_general_ci NULL DEFAULT NULL,
  `state` smallint NULL DEFAULT NULL,
  `case_type` smallint NULL DEFAULT NULL,
  `type` smallint NULL DEFAULT NULL,
  `team_id` bigint NULL DEFAULT NULL,
  PRIMARY KEY (`id`) USING BTREE,
  INDEX `ui_case_team_id_2c8408c1_fk_project_id`(`team_id`) USING BTREE,
  CONSTRAINT `ui_case_team_id_2c8408c1_fk_project_id` FOREIGN KEY (`team_id`) REFERENCES `project` (`id`) ON DELETE RESTRICT ON UPDATE RESTRICT
) ENGINE = InnoDB AUTO_INCREMENT = 13 CHARACTER SET = utf8mb4 COLLATE = utf8mb4_general_ci ROW_FORMAT = Dynamic;

-- ----------------------------
-- Records of ui_case
-- ----------------------------











-- ----------------------------
-- Table structure for ui_case_group
-- ----------------------------
DROP TABLE IF EXISTS `ui_case_group`;
CREATE TABLE `ui_case_group`  (
  `id` bigint NOT NULL AUTO_INCREMENT,
  `name` varchar(64) CHARACTER SET utf8mb4 COLLATE utf8mb4_general_ci NOT NULL,
  `case_id` varchar(1048) CHARACTER SET utf8mb4 COLLATE utf8mb4_general_ci NULL DEFAULT NULL,
  `case_name` varchar(1048) CHARACTER SET utf8mb4 COLLATE utf8mb4_general_ci NULL DEFAULT NULL,
  `state` smallint NULL DEFAULT NULL,
  `team_id` bigint NULL DEFAULT NULL,
  `test_obj_id` bigint NULL DEFAULT NULL,
  `time_name_id` bigint NULL DEFAULT NULL,
  `case_people_id` bigint NULL DEFAULT NULL,
  `timing_actuator_id` bigint NULL DEFAULT NULL,
  PRIMARY KEY (`id`) USING BTREE,
  INDEX `ui_case_group_team_id_0edd66b8_fk_project_id`(`team_id`) USING BTREE,
  INDEX `ui_case_group_test_obj_id_30b53ba7_fk_test_obj_id`(`test_obj_id`) USING BTREE,
  INDEX `ui_case_group_time_name_id_57ada98f_fk_time_tasks_id`(`time_name_id`) USING BTREE,
  INDEX `ui_case_group_case_people_id_a818d914_fk_user_id`(`case_people_id`) USING BTREE,
  INDEX `ui_case_group_timing_actuator_id_9bfd2198_fk_user_id`(`timing_actuator_id`) USING BTREE,
  CONSTRAINT `ui_case_group_case_people_id_a818d914_fk_user_id` FOREIGN KEY (`case_people_id`) REFERENCES `user` (`id`) ON DELETE RESTRICT ON UPDATE RESTRICT,
  CONSTRAINT `ui_case_group_team_id_0edd66b8_fk_project_id` FOREIGN KEY (`team_id`) REFERENCES `project` (`id`) ON DELETE RESTRICT ON UPDATE RESTRICT,
  CONSTRAINT `ui_case_group_test_obj_id_30b53ba7_fk_test_obj_id` FOREIGN KEY (`test_obj_id`) REFERENCES `test_obj` (`id`) ON DELETE RESTRICT ON UPDATE RESTRICT,
  CONSTRAINT `ui_case_group_time_name_id_57ada98f_fk_time_tasks_id` FOREIGN KEY (`time_name_id`) REFERENCES `time_tasks` (`id`) ON DELETE RESTRICT ON UPDATE RESTRICT,
  CONSTRAINT `ui_case_group_timing_actuator_id_9bfd2198_fk_user_id` FOREIGN KEY (`timing_actuator_id`) REFERENCES `user` (`id`) ON DELETE RESTRICT ON UPDATE RESTRICT
) ENGINE = InnoDB AUTO_INCREMENT = 7 CHARACTER SET = utf8mb4 COLLATE = utf8mb4_general_ci ROW_FORMAT = Dynamic;

-- ----------------------------
-- Records of ui_case_group
-- ----------------------------




-- ----------------------------
-- Table structure for ui_case_group_environment
-- ----------------------------
DROP TABLE IF EXISTS `ui_case_group_environment`;
CREATE TABLE `ui_case_group_environment`  (
  `id` bigint NOT NULL AUTO_INCREMENT,
  `sort` int NULL DEFAULT NULL,
  `case_id` bigint NULL DEFAULT NULL,
  `team_id` bigint NULL DEFAULT NULL,
  `test_obj_id` bigint NULL DEFAULT NULL,
  PRIMARY KEY (`id`) USING BTREE,
  INDEX `ui_case_group_environment_case_id_5bd234c2_fk_ui_case_id`(`case_id`) USING BTREE,
  INDEX `ui_case_group_environment_team_id_fde2afea_fk_ui_case_group_id`(`team_id`) USING BTREE,
  INDEX `ui_case_group_environment_test_obj_id_a0a2cf83_fk_test_obj_id`(`test_obj_id`) USING BTREE,
  CONSTRAINT `ui_case_group_environment_case_id_5bd234c2_fk_ui_case_id` FOREIGN KEY (`case_id`) REFERENCES `ui_case` (`id`) ON DELETE RESTRICT ON UPDATE RESTRICT,
  CONSTRAINT `ui_case_group_environment_team_id_fde2afea_fk_ui_case_group_id` FOREIGN KEY (`team_id`) REFERENCES `ui_case_group` (`id`) ON DELETE RESTRICT ON UPDATE RESTRICT,
  CONSTRAINT `ui_case_group_environment_test_obj_id_a0a2cf83_fk_test_obj_id` FOREIGN KEY (`test_obj_id`) REFERENCES `test_obj` (`id`) ON DELETE RESTRICT ON UPDATE RESTRICT
) ENGINE = InnoDB AUTO_INCREMENT = 1 CHARACTER SET = utf8mb4 COLLATE = utf8mb4_general_ci ROW_FORMAT = Dynamic;

-- ----------------------------
-- Records of ui_case_group_environment
-- ----------------------------

-- ----------------------------
-- Table structure for ui_config
-- ----------------------------
DROP TABLE IF EXISTS `ui_config`;
CREATE TABLE `ui_config`  (
  `id` bigint NOT NULL AUTO_INCREMENT,
  `local_port` varchar(64) CHARACTER SET utf8mb4 COLLATE utf8mb4_general_ci NULL DEFAULT NULL,
  `browser_path` varchar(1024) CHARACTER SET utf8mb4 COLLATE utf8mb4_general_ci NULL DEFAULT NULL,
  `equipment` varchar(64) CHARACTER SET utf8mb4 COLLATE utf8mb4_general_ci NULL DEFAULT NULL,
  `package` varchar(64) CHARACTER SET utf8mb4 COLLATE utf8mb4_general_ci NULL DEFAULT NULL,
  `user_id_id` bigint NULL DEFAULT NULL,
  PRIMARY KEY (`id`) USING BTREE,
  INDEX `ui_config_user_id_id_7373b4ea_fk_user_id`(`user_id_id`) USING BTREE,
  CONSTRAINT `ui_config_user_id_id_7373b4ea_fk_user_id` FOREIGN KEY (`user_id_id`) REFERENCES `user` (`id`) ON DELETE RESTRICT ON UPDATE RESTRICT
) ENGINE = InnoDB AUTO_INCREMENT = 4 CHARACTER SET = utf8mb4 COLLATE = utf8mb4_general_ci ROW_FORMAT = Dynamic;

-- ----------------------------
-- Records of ui_config
-- ----------------------------




-- ----------------------------
-- Table structure for ui_ele
-- ----------------------------
DROP TABLE IF EXISTS `ui_ele`;
CREATE TABLE `ui_ele`  (
  `id` bigint NOT NULL AUTO_INCREMENT,
  `name` varchar(64) CHARACTER SET utf8mb4 COLLATE utf8mb4_general_ci NOT NULL,
  `exp` smallint NOT NULL,
  `loc` varchar(1048) CHARACTER SET utf8mb4 COLLATE utf8mb4_general_ci NOT NULL,
  `sleep` int NULL DEFAULT NULL,
  `sub` int NULL DEFAULT NULL,
  `page_id` bigint NULL DEFAULT NULL,
  PRIMARY KEY (`id`) USING BTREE,
  INDEX `ui_ele_page_id_c5a5d0e4_fk_ui_page_id`(`page_id`) USING BTREE,
  CONSTRAINT `ui_ele_page_id_c5a5d0e4_fk_ui_page_id` FOREIGN KEY (`page_id`) REFERENCES `ui_page` (`id`) ON DELETE RESTRICT ON UPDATE RESTRICT
) ENGINE = InnoDB AUTO_INCREMENT = 154 CHARACTER SET = utf8mb4 COLLATE = utf8mb4_general_ci ROW_FORMAT = Dynamic;

-- ----------------------------
-- Records of ui_ele
-- ----------------------------























































































































-- ----------------------------
-- Table structure for ui_page
-- ----------------------------
DROP TABLE IF EXISTS `ui_page`;
CREATE TABLE `ui_page`  (
  `id` bigint NOT NULL AUTO_INCREMENT,
  `name` varchar(64) CHARACTER SET utf8mb4 COLLATE utf8mb4_general_ci NOT NULL,
  `url` varchar(128) CHARACTER SET utf8mb4 COLLATE utf8mb4_general_ci NOT NULL,
  `type` smallint NOT NULL,
  `team_id` bigint NULL DEFAULT NULL,
  PRIMARY KEY (`id`) USING BTREE,
  INDEX `ui_page_team_id_28389ace_fk_project_id`(`team_id`) USING BTREE,
  CONSTRAINT `ui_page_team_id_28389ace_fk_project_id` FOREIGN KEY (`team_id`) REFERENCES `project` (`id`) ON DELETE RESTRICT ON UPDATE RESTRICT
) ENGINE = InnoDB AUTO_INCREMENT = 50 CHARACTER SET = utf8mb4 COLLATE = utf8mb4_general_ci ROW_FORMAT = Dynamic;

-- ----------------------------
-- Records of ui_page
-- ----------------------------















-- ----------------------------
-- Table structure for ui_public
-- ----------------------------
DROP TABLE IF EXISTS `ui_public`;
CREATE TABLE `ui_public`  (
  `id` bigint NOT NULL AUTO_INCREMENT,
  `name` varchar(64) CHARACTER SET utf8mb4 COLLATE utf8mb4_general_ci NOT NULL,
  `key` varchar(128) CHARACTER SET utf8mb4 COLLATE utf8mb4_general_ci NULL DEFAULT NULL,
  `value` varchar(2048) CHARACTER SET utf8mb4 COLLATE utf8mb4_general_ci NULL DEFAULT NULL,
  `state` smallint NULL DEFAULT NULL,
  `type` smallint NULL DEFAULT NULL,
  `team_id` bigint NULL DEFAULT NULL,
  PRIMARY KEY (`id`) USING BTREE,
  INDEX `ui_public_team_id_a042d836_fk_project_id`(`team_id`) USING BTREE,
  CONSTRAINT `ui_public_team_id_a042d836_fk_project_id` FOREIGN KEY (`team_id`) REFERENCES `project` (`id`) ON DELETE RESTRICT ON UPDATE RESTRICT
) ENGINE = InnoDB AUTO_INCREMENT = 1 CHARACTER SET = utf8mb4 COLLATE = utf8mb4_general_ci ROW_FORMAT = Dynamic;

-- ----------------------------
-- Records of ui_public
-- ----------------------------

-- ----------------------------
-- Table structure for ui_result
-- ----------------------------
DROP TABLE IF EXISTS `ui_result`;
CREATE TABLE `ui_result`  (
  `id` bigint NOT NULL AUTO_INCREMENT,
  `ele_name` varchar(1048) CHARACTER SET utf8mb4 COLLATE utf8mb4_general_ci NULL DEFAULT NULL,
  `existence` smallint NULL DEFAULT NULL,
  `picture` varchar(1048) CHARACTER SET utf8mb4 COLLATE utf8mb4_general_ci NULL DEFAULT NULL,
  `msg` varchar(1048) CHARACTER SET utf8mb4 COLLATE utf8mb4_general_ci NULL DEFAULT NULL,
  `state` smallint NULL DEFAULT NULL,
  `case_id` bigint NULL DEFAULT NULL,
  `case_group_id` bigint NULL DEFAULT NULL,
  `team_id` bigint NULL DEFAULT NULL,
  `test_obj_id` bigint NULL DEFAULT NULL,
  PRIMARY KEY (`id`) USING BTREE,
  INDEX `ui_result_case_id_c2385cf3_fk_ui_case_id`(`case_id`) USING BTREE,
  INDEX `ui_result_case_group_id_c59b5692_fk_ui_case_group_id`(`case_group_id`) USING BTREE,
  INDEX `ui_result_team_id_02b72929_fk_project_id`(`team_id`) USING BTREE,
  INDEX `ui_result_test_obj_id_f23df624_fk_test_obj_id`(`test_obj_id`) USING BTREE,
  CONSTRAINT `ui_result_case_group_id_c59b5692_fk_ui_case_group_id` FOREIGN KEY (`case_group_id`) REFERENCES `ui_case_group` (`id`) ON DELETE RESTRICT ON UPDATE RESTRICT,
  CONSTRAINT `ui_result_case_id_c2385cf3_fk_ui_case_id` FOREIGN KEY (`case_id`) REFERENCES `ui_case` (`id`) ON DELETE RESTRICT ON UPDATE RESTRICT,
  CONSTRAINT `ui_result_team_id_02b72929_fk_project_id` FOREIGN KEY (`team_id`) REFERENCES `project` (`id`) ON DELETE RESTRICT ON UPDATE RESTRICT,
  CONSTRAINT `ui_result_test_obj_id_f23df624_fk_test_obj_id` FOREIGN KEY (`test_obj_id`) REFERENCES `test_obj` (`id`) ON DELETE RESTRICT ON UPDATE RESTRICT
) ENGINE = InnoDB AUTO_INCREMENT = 17 CHARACTER SET = utf8mb4 COLLATE = utf8mb4_general_ci ROW_FORMAT = Dynamic;

-- ----------------------------
-- Records of ui_result
-- ----------------------------














-- ----------------------------
-- Table structure for ui_run_sort
-- ----------------------------
DROP TABLE IF EXISTS `ui_run_sort`;
CREATE TABLE `ui_run_sort`  (
  `id` bigint NOT NULL AUTO_INCREMENT,
  `ope_type` varchar(1048) CHARACTER SET utf8mb4 COLLATE utf8mb4_general_ci NULL DEFAULT NULL,
  `ass_type` varchar(1048) CHARACTER SET utf8mb4 COLLATE utf8mb4_general_ci NULL DEFAULT NULL,
  `ope_value` varchar(1048) CHARACTER SET utf8mb4 COLLATE utf8mb4_general_ci NULL DEFAULT NULL,
  `ope_value_key` varchar(64) CHARACTER SET utf8mb4 COLLATE utf8mb4_general_ci NULL DEFAULT NULL,
  `ass_value` varchar(1048) CHARACTER SET utf8mb4 COLLATE utf8mb4_general_ci NULL DEFAULT NULL,
  `run_sort` int NULL DEFAULT NULL,
  `case_id` bigint NULL DEFAULT NULL,
  `el_name_id` bigint NULL DEFAULT NULL,
  `el_page_id` bigint NULL DEFAULT NULL,
  `el_name_b_id` bigint NULL DEFAULT NULL,
  PRIMARY KEY (`id`) USING BTREE,
  INDEX `ui_run_sort_case_id_9e28dcf2_fk_ui_case_id`(`case_id`) USING BTREE,
  INDEX `ui_run_sort_el_name_id_25792dec_fk_ui_ele_id`(`el_name_id`) USING BTREE,
  INDEX `ui_run_sort_el_page_id_7de2b5ba_fk_ui_page_id`(`el_page_id`) USING BTREE,
  INDEX `ui_run_sort_el_name_b_id_55b45f3d_fk_ui_ele_id`(`el_name_b_id`) USING BTREE,
  CONSTRAINT `ui_run_sort_case_id_9e28dcf2_fk_ui_case_id` FOREIGN KEY (`case_id`) REFERENCES `ui_case` (`id`) ON DELETE RESTRICT ON UPDATE RESTRICT,
  CONSTRAINT `ui_run_sort_el_name_b_id_55b45f3d_fk_ui_ele_id` FOREIGN KEY (`el_name_b_id`) REFERENCES `ui_ele` (`id`) ON DELETE RESTRICT ON UPDATE RESTRICT,
  CONSTRAINT `ui_run_sort_el_name_id_25792dec_fk_ui_ele_id` FOREIGN KEY (`el_name_id`) REFERENCES `ui_ele` (`id`) ON DELETE RESTRICT ON UPDATE RESTRICT,
  CONSTRAINT `ui_run_sort_el_page_id_7de2b5ba_fk_ui_page_id` FOREIGN KEY (`el_page_id`) REFERENCES `ui_page` (`id`) ON DELETE RESTRICT ON UPDATE RESTRICT
) ENGINE = InnoDB AUTO_INCREMENT = 118 CHARACTER SET = utf8mb4 COLLATE = utf8mb4_general_ci ROW_FORMAT = Dynamic;

-- ----------------------------
-- Records of ui_run_sort
-- ----------------------------












































































-- ----------------------------
-- Table structure for user
-- ----------------------------
DROP TABLE IF EXISTS `user`;
CREATE TABLE `user`  (
  `id` bigint NOT NULL AUTO_INCREMENT,
  `nickname` varchar(64) CHARACTER SET utf8mb4 COLLATE utf8mb4_general_ci NULL DEFAULT NULL,
  `username` varchar(64) CHARACTER SET utf8mb4 COLLATE utf8mb4_general_ci NULL DEFAULT NULL,
  `password` varchar(64) CHARACTER SET utf8mb4 COLLATE utf8mb4_general_ci NULL DEFAULT NULL,
  `ip` varchar(64) CHARACTER SET utf8mb4 COLLATE utf8mb4_general_ci NULL DEFAULT NULL,
  `lastLoginTime` time(6) NULL DEFAULT NULL,
  `department_id` bigint NULL DEFAULT NULL,
  `role_id` bigint NULL DEFAULT NULL,
  `mailbox` varchar(64) CHARACTER SET utf8mb4 COLLATE utf8mb4_general_ci NULL DEFAULT NULL,
  PRIMARY KEY (`id`) USING BTREE,
  INDEX `user_department_id_4fbe9b40_fk_project_id`(`department_id`) USING BTREE,
  INDEX `user_role_id_c3a87a3d_fk_role_id`(`role_id`) USING BTREE,
  CONSTRAINT `user_department_id_4fbe9b40_fk_project_id` FOREIGN KEY (`department_id`) REFERENCES `project` (`id`) ON DELETE RESTRICT ON UPDATE RESTRICT,
  CONSTRAINT `user_role_id_c3a87a3d_fk_role_id` FOREIGN KEY (`role_id`) REFERENCES `role` (`id`) ON DELETE RESTRICT ON UPDATE RESTRICT
) ENGINE = InnoDB AUTO_INCREMENT = 11 CHARACTER SET = utf8mb4 COLLATE = utf8mb4_general_ci ROW_FORMAT = Dynamic;

-- ----------------------------
-- Records of user
-- ----------------------------










SET FOREIGN_KEY_CHECKS = 1;
