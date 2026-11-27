#!/usr/bin/env ruby
# Change only a disposable checkout. No environment files or new schemes are created.
require 'xcodeproj'
require 'rexml/document'
require 'pathname'

abort 'Usage: prepare.rb PROJECT' unless ARGV.length == 1
root = File.realpath(ARGV[0])
bundle_id = ENV.fetch('IOS_BUNDLE_ID', '')
scheme_name = ENV.fetch('IOS_SCHEME', 'Runner')
scheme_name = 'Runner' if scheme_name.empty?
abort 'Invalid IOS_BUNDLE_ID' unless bundle_id.match?(/\A[A-Za-z0-9][A-Za-z0-9-]*(\.[A-Za-z0-9][A-Za-z0-9-]*)+\z/)
abort 'Invalid IOS_SCHEME' unless scheme_name.match?(/\A[A-Za-z][A-Za-z0-9_-]*\z/)
project_path = File.join(root, 'ios/Runner.xcodeproj')
abort 'Expected ios/Runner.xcodeproj' unless File.directory?(project_path)
abort 'Xcode project must stay inside the checkout' unless File.realpath(project_path).start_with?(root + File::SEPARATOR) && File.realpath(File.join(project_path, 'project.pbxproj')).start_with?(root + File::SEPARATOR)
project = Xcodeproj::Project.open(project_path)
runner = project.targets.find { |target| target.name == 'Runner' && target.product_type == 'com.apple.product-type.application' }
abort 'Expected a Runner application target' unless runner
abort 'App extensions/custom targets require a reviewed central adapter' unless project.targets.all? do |target|
  target == runner || target.product_type == 'com.apple.product-type.bundle.unit-test'
end
scheme_path = File.join(project_path, 'xcshareddata/xcschemes', "#{scheme_name}.xcscheme")
abort 'IOS_SCHEME must select an existing shared scheme' unless File.file?(scheme_path)
scheme = REXML::Document.new(File.read(scheme_path))
references = REXML::XPath.match(scheme, '//BuildableReference')
abort 'Selected scheme must build Runner' unless references.any? { |ref| ref.attributes['BlueprintIdentifier'] == runner.uuid }
%w[LaunchAction ArchiveAction].each do |action|
  config_name = scheme.root.elements[action]&.attributes&.[]('buildConfiguration')
  abort "Selected scheme lacks a valid #{action} configuration" unless runner.build_configurations.any? { |config| config.name == config_name }
end
# Custom plist locations are supported only when they resolve within this checkout.
plists = runner.build_configurations.map do |config|
  owner = project.build_configurations.find { |entry| entry.name == config.name }
  path = config.build_settings['INFOPLIST_FILE'] || owner&.build_settings&.[]('INFOPLIST_FILE')
  abort 'Generated or xcconfig-defined Info.plists require a reviewed central adapter' unless path.is_a?(String) && !path.empty?
  path = path.gsub('$(SRCROOT)', File.join(root, 'ios')).gsub('${SRCROOT}', File.join(root, 'ios'))
             .gsub('$(PROJECT_DIR)', File.join(root, 'ios')).gsub('${PROJECT_DIR}', File.join(root, 'ios'))
  abort 'Unresolved Info.plist build variable' if path.include?('$')
  path = File.expand_path(path, File.join(root, 'ios'))
  abort 'Info.plist must be an existing file inside the checkout' unless File.file?(path) && File.realpath(path).start_with?(root + File::SEPARATOR)
  path
end.uniq
# Read all inputs before saving; leave signing, namespace, dependencies and schemes intact.
contents = plists.to_h { |path| [path, Xcodeproj::Plist.read_from_path(path)] }
runner.build_configurations.each do |config|
  config.build_settings['PRODUCT_BUNDLE_IDENTIFIER'] = bundle_id
end
contents.each do |path, info|
  info['CFBundleIdentifier'] = '$(PRODUCT_BUNDLE_IDENTIFIER)'
  Xcodeproj::Plist.write_to_path(info, path)
end
project.save
puts 'Applied the configured iOS bundle ID to the disposable checkout.'
